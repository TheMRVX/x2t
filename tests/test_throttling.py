"""Unit tests for ThrottlingMiddleware and URL hostname detection."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import pytest
from aiogram.types import Message

from x2t.bot.middlewares.throttling import ThrottlingMiddleware, contains_supported_x_url


@pytest.mark.parametrize(
    "text",
    [
        "https://x.com/NASA/status/1835700854378123456",
        "https://twitter.com/NASA/status/1835700854378123456",
        "https://mobile.twitter.com/SpaceX/media",
        "https://www.x.com/elonmusk",
        "Check out this clip: https://x.com/NASA/status/1835700854378123456!",
        "Look here (https://twitter.com/elonmusk) for updates.",
        "x.com/NASA/status/1835700854378123456",
        "https://fxtwitter.com/NASA/status/1835700854378123456",
        "https://vxtwitter.com/NASA/status/1835700854378123456",
        "https://fixupx.com/NASA/status/1835700854378123456",
    ],
)
def test_contains_supported_x_url_accepts_valid_links(text):
    assert contains_supported_x_url(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "hello world",
        "https://evil-x.com/NASA/status/1835700854378123456",
        "https://evil.com/x.com/NASA/status/1835700854378123456",
        "https://evil.com/?next=https://twitter.com/NASA",
        "https://x.com@evil.com/NASA/status/1835700854378123456",
        "https://matrix.com/news",
        "ftp://x.com/NASA/status/1835700854378123456",
        "http://[invalid-ipv6",
    ],
)
def test_contains_supported_x_url_rejects_non_x_or_spoofed_links(text):
    assert contains_supported_x_url(text) is False


def _make_message(user_id: int, text: str) -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.from_user = SimpleNamespace(id=user_id)
    msg.text = text
    msg.reply = AsyncMock()
    return msg


@pytest.mark.asyncio
async def test_throttling_replies_on_rapid_x_link_and_blocks_handler():
    middleware = ThrottlingMiddleware(limit=60.0)
    handler = AsyncMock(return_value="ok")

    first = _make_message(101, "https://x.com/NASA/status/1")
    second = _make_message(101, "Check this https://mobile.twitter.com/NASA/status/2!")

    result1 = await middleware(handler, first, {})
    assert result1 == "ok"
    assert handler.await_count == 1
    first.reply.assert_not_awaited()

    result2 = await middleware(handler, second, {})
    assert result2 is None
    assert handler.await_count == 1
    second.reply.assert_awaited_once()


@pytest.mark.asyncio
async def test_throttling_silently_drops_rapid_spoofed_or_plain_messages():
    middleware = ThrottlingMiddleware(limit=60.0)
    handler = AsyncMock(return_value="ok")

    first = _make_message(202, "https://x.com/NASA/status/1")
    spoofed = _make_message(202, "https://evil.com/x.com/NASA/status/2")
    plain = _make_message(202, "سلام")

    await middleware(handler, first, {})
    await middleware(handler, spoofed, {})
    await middleware(handler, plain, {})

    assert handler.await_count == 1
    spoofed.reply.assert_not_awaited()
    plain.reply.assert_not_awaited()


@pytest.mark.asyncio
async def test_throttling_allows_request_after_cooldown(monkeypatch):
    current_time = [1000.0]
    monkeypatch.setattr("x2t.bot.middlewares.throttling.time.time", lambda: current_time[0])

    middleware = ThrottlingMiddleware(limit=2.0)
    handler = AsyncMock(return_value="ok")

    msg1 = _make_message(303, "https://x.com/NASA/status/1")
    msg2 = _make_message(303, "https://x.com/NASA/status/2")

    await middleware(handler, msg1, {})
    current_time[0] += 3.0
    result2 = await middleware(handler, msg2, {})

    assert result2 == "ok"
    assert handler.await_count == 2
    msg2.reply.assert_not_awaited()


@pytest.mark.asyncio
async def test_throttling_passes_through_non_message_events():
    middleware = ThrottlingMiddleware(limit=60.0)
    handler = AsyncMock(return_value="passed")

    non_message = SimpleNamespace(from_user=None)
    result = await middleware(handler, non_message, {})

    assert result == "passed"
    handler.assert_awaited_once()
