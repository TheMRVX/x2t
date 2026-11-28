"""Unit tests for MTProtoClient startup retries, health checks, and lazy reconnection."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from pyrogram.errors import FloodWait

from x2t.bot.services.mtproto_client import MTProtoClient


def _make_fake_client(start_side_effect=None, is_connected: bool = True):
    """Build a mock Pyrogram Client with async start/stop."""
    app = MagicMock()
    app.is_connected = is_connected
    app.start = AsyncMock(side_effect=start_side_effect)
    app.stop = AsyncMock()
    return app


@pytest.mark.asyncio
async def test_mtproto_start_retries_transient_error_and_succeeds(monkeypatch):
    monkeypatch.setattr("x2t.bot.services.mtproto_client.STARTUP_RETRY_DELAYS", (0.0, 0.0))
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_id", 12345)
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_hash", "dummy_hash")
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.bot_token", "dummy_token")

    attempts = 0

    def client_factory(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return _make_fake_client(start_side_effect=RuntimeError("500 RPC_CALL_FAIL"))
        return _make_fake_client()

    client = MTProtoClient()
    with patch("x2t.bot.services.mtproto_client.Client", side_effect=client_factory):
        await client.start()

    assert attempts == 2
    assert client.is_ready() is True


@pytest.mark.asyncio
async def test_mtproto_ensure_ready_reconnects_after_cooldown(monkeypatch):
    monkeypatch.setattr("x2t.bot.services.mtproto_client.STARTUP_RETRY_DELAYS", (0.0,))
    monkeypatch.setattr("x2t.bot.services.mtproto_client.RECONNECT_BASE_DELAY", 30.0)
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_id", 12345)
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_hash", "dummy_hash")
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.bot_token", "dummy_token")

    now = 100.0
    monkeypatch.setattr("x2t.bot.services.mtproto_client.time.monotonic", lambda: now)

    should_fail = True
    created = 0

    def client_factory(*args, **kwargs):
        nonlocal created
        created += 1
        if should_fail:
            return _make_fake_client(start_side_effect=RuntimeError("500 RPC_CALL_FAIL"))
        return _make_fake_client()

    client = MTProtoClient()
    with patch("x2t.bot.services.mtproto_client.Client", side_effect=client_factory):
        await client.start()
        assert client.is_ready() is False
        assert created == 2  # 1 initial + 1 startup retry

        # During cooldown, ensure_ready must not call Client() again
        should_fail = False
        assert await client.ensure_ready() is False
        assert created == 2

        # After cooldown expires, ensure_ready reconnects
        now += 61.0
        assert await client.ensure_ready() is True
        assert created == 3
        assert client.is_ready() is True


@pytest.mark.asyncio
async def test_mtproto_flood_wait_stops_startup_retries_and_sets_cooldown(monkeypatch):
    monkeypatch.setattr("x2t.bot.services.mtproto_client.STARTUP_RETRY_DELAYS", (0.0, 0.0))
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_id", 12345)
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_hash", "dummy_hash")
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.bot_token", "dummy_token")

    now = 500.0
    monkeypatch.setattr("x2t.bot.services.mtproto_client.time.monotonic", lambda: now)

    created = 0

    def client_factory(*args, **kwargs):
        nonlocal created
        created += 1
        return _make_fake_client(start_side_effect=FloodWait(value=42))

    client = MTProtoClient()
    with patch("x2t.bot.services.mtproto_client.Client", side_effect=client_factory):
        await client.start()
        assert created == 1  # Stopped immediately on FloodWait
        assert client.is_ready() is False
        assert await client.ensure_ready() is False
        assert created == 1


@pytest.mark.asyncio
async def test_mtproto_concurrent_ensure_ready_coalesces_under_lock(monkeypatch):
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_id", 12345)
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_hash", "dummy_hash")
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.bot_token", "dummy_token")

    created = 0

    async def slow_start():
        await asyncio.sleep(0.02)

    def client_factory(*args, **kwargs):
        nonlocal created
        created += 1
        app = MagicMock()
        app.is_connected = True
        app.start = AsyncMock(side_effect=slow_start)
        app.stop = AsyncMock()
        return app

    client = MTProtoClient()
    client._enabled = True

    with patch("x2t.bot.services.mtproto_client.Client", side_effect=client_factory):
        results = await asyncio.gather(*(client.ensure_ready() for _ in range(5)))

    assert results == [True, True, True, True, True]
    assert created == 1


@pytest.mark.asyncio
async def test_mtproto_detects_disconnect_and_respects_disabled_state(monkeypatch):
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_id", 12345)
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.api_hash", "dummy_hash")
    monkeypatch.setattr("x2t.bot.services.mtproto_client.bot_config.bot_token", "dummy_token")

    client = MTProtoClient()
    # Not started yet -> ensure_ready must stay disabled
    assert await client.ensure_ready() is False

    app1 = _make_fake_client(is_connected=True)
    app2 = _make_fake_client(is_connected=True)
    apps = iter([app1, app2])

    with patch("x2t.bot.services.mtproto_client.Client", side_effect=lambda *a, **kw: next(apps)):
        await client.start()
        assert client.is_ready() is True

        # Simulate silent TCP disconnect
        app1.is_connected = False
        assert client.is_ready() is False

        # ensure_ready reconnects with a fresh Client
        assert await client.ensure_ready() is True
        assert client.is_ready() is True

        await client.stop()
        assert client.is_ready() is False
        assert await client.ensure_ready() is False
