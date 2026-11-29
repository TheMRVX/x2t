"""Unit and integration tests for x2t extractor and downloader."""

from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

import x2t
from x2t.core.extractor import XMediaExtractor
from x2t.exceptions import NetworkConnectionError
from x2t.models import MediaItem, MediaType, PostMediaResult


# =========================================================================
# Deterministic Offline Unit Tests (run in default CI)
# =========================================================================

def _make_sample_video_result(tweet_id: str = "1349794411333394432") -> PostMediaResult:
    return PostMediaResult(
        tweet_id=tweet_id,
        original_url=f"https://twitter.com/BrooklynNets/status/{tweet_id}",
        canonical_url=f"https://x.com/BrooklynNets/status/{tweet_id}",
        author_username="BrooklynNets",
        author_name="Brooklyn Nets",
        items=[
            MediaItem(
                id="1",
                type=MediaType.VIDEO,
                url="https://video.twimg.com/ext_tw_video/1/pu/vid/1280x720/sample.mp4",
                width=1280,
                height=720,
                bitrate=2176000,
            )
        ],
    )


def _make_sample_multi_media_result(tweet_id: str = "1577719286659006464") -> PostMediaResult:
    return PostMediaResult(
        tweet_id=tweet_id,
        original_url=f"https://twitter.com/UltimaShadowX/status/{tweet_id}",
        canonical_url=f"https://x.com/UltimaShadowX/status/{tweet_id}",
        author_username="UltimaShadowX",
        items=[
            MediaItem(
                id=str(i),
                type=MediaType.VIDEO,
                url=f"https://video.twimg.com/ext_tw_video/{i}/sample_{i}.mp4",
                width=1280,
                height=720,
            )
            for i in range(1, 5)
        ],
    )


def test_extract_video_tweet_offline():
    """Verify single-video extraction and metadata using mocked backend."""
    extractor = XMediaExtractor()
    sample = _make_sample_video_result()

    with patch.object(extractor.graphql_backend, "has_auth_token", return_value=False), \
         patch.object(extractor.fxtwitter_backend, "extract", return_value=sample) as mock_fx:
        result = extractor.extract_info(sample.original_url, use_cache=False)

    mock_fx.assert_called_once_with(sample.original_url)
    assert result.tweet_id == "1349794411333394432"
    assert result.has_media is True
    assert result.video_count == 1
    assert result.author_username == "BrooklynNets"
    first = result.items[0]
    assert first.type == MediaType.VIDEO
    assert first.url.startswith("https://video.twimg.com/")
    assert first.width == 1280
    assert first.height == 720


def test_extract_multi_media_fallback_cascade_offline():
    """Verify extractor falls back across backends when upstream resolvers fail."""
    extractor = XMediaExtractor()
    sample = _make_sample_multi_media_result()

    with patch.object(extractor.graphql_backend, "has_auth_token", return_value=False), \
         patch.object(extractor.fxtwitter_backend, "extract", side_effect=RuntimeError("fx failed")), \
         patch.object(extractor.graphql_backend, "extract", side_effect=RuntimeError("gql failed")), \
         patch.object(extractor.ytdlp_backend, "extract", side_effect=RuntimeError("ytdlp failed")), \
         patch.object(extractor.syndication_backend, "extract", return_value=sample) as mock_syn:
        result = extractor.extract_info(sample.original_url, use_cache=False)

    mock_syn.assert_called_once_with(sample.original_url)
    assert result.tweet_id == "1577719286659006464"
    assert result.media_count == 4
    assert all(item.type == MediaType.VIDEO for item in result.items)


def test_extract_maps_connect_timeout_to_network_error_offline():
    """Verify ConnectTimeout errors across all backends raise NetworkConnectionError."""
    extractor = XMediaExtractor()

    with patch.object(extractor.graphql_backend, "has_auth_token", return_value=False), \
         patch.object(extractor.fxtwitter_backend, "extract", side_effect=RuntimeError("ConnectTimeout")), \
         patch.object(extractor.graphql_backend, "extract", side_effect=RuntimeError("ConnectTimeout")), \
         patch.object(extractor.ytdlp_backend, "extract", side_effect=RuntimeError("ConnectTimeout")), \
         patch.object(extractor.syndication_backend, "extract", side_effect=RuntimeError("ConnectTimeout")):
        with pytest.raises(NetworkConnectionError):
            extractor.extract_info("https://x.com/NASA/status/1234567890", use_cache=False)


def test_download_media_offline(tmp_path):
    """Verify MediaDownloader streams and saves all 4 items to tmp_path without live network calls."""
    extractor = XMediaExtractor()
    sample = _make_sample_multi_media_result()
    payload = b"\x00" * 2048  # 2 KB synthetic media payload

    class _FakeResponse:
        def raise_for_status(self):
            return None

        async def aiter_bytes(self, chunk_size: int = 65536):
            yield payload

    @asynccontextmanager
    async def _fake_stream(self, method: str, url: str):
        assert method == "GET"
        assert url.startswith("https://video.twimg.com/")
        yield _FakeResponse()

    with patch.object(extractor, "extract_info", return_value=sample), \
         patch("x2t.core.downloader.httpx.AsyncClient.stream", new=_fake_stream):
        result = extractor.download_media(sample.original_url, output_dir=tmp_path)

    assert result.media_count == 4
    for item in result.items:
        assert item.is_downloaded is True
        assert item.local_path is not None
        assert Path(item.local_path).exists()
        assert item.size_bytes == len(payload)


# =========================================================================
# Live Network Integration Tests (opt-in: `pytest -m integration -v`)
# =========================================================================

@pytest.mark.integration
def test_extract_video_tweet():
    """Live integration test extracting a standard video post from X/Twitter."""
    result = x2t.extract_media("https://twitter.com/BrooklynNets/status/1349794411333394432")
    assert result.tweet_id == "1349794411333394432"
    assert result.has_media is True
    assert result.video_count >= 1
    assert result.author_username == "BrooklynNets"
    first = result.items[0]
    assert first.type in (MediaType.VIDEO, MediaType.GIF)
    assert first.url.startswith("https://video.twimg.com/")
    assert first.width is not None
    assert first.height is not None


@pytest.mark.integration
def test_extract_multi_media_tweet():
    """Live integration test extracting a post with 4 media items from X/Twitter."""
    result = x2t.extract_media("https://twitter.com/UltimaShadowX/status/1577719286659006464")
    assert result.tweet_id == "1577719286659006464"
    assert result.media_count == 4
    for item in result.items:
        assert item.type in (MediaType.VIDEO, MediaType.GIF)
        assert item.url.startswith("https://video.twimg.com/")


@pytest.mark.integration
def test_download_media(tmp_path):
    """Live integration test downloading media to a temporary directory."""
    result = x2t.download_media(
        "https://twitter.com/UltimaShadowX/status/1577719286659006464",
        output_dir=tmp_path,
    )
    assert result.media_count == 4
    for item in result.items:
        assert item.is_downloaded is True
        assert item.local_path is not None
        assert item.size_bytes > 1000  # valid file size (>1KB)
