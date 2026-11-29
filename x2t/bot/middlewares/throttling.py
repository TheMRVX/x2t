"""Anti-flood / Rate limiting middleware for Telegram messages."""

import time
from typing import Any, Awaitable, Callable, Dict, Optional
from urllib.parse import urlparse
from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from x2t.bot.config import bot_config

SUPPORTED_X_DOMAINS = frozenset(
    {
        "x.com",
        "twitter.com",
        "fxtwitter.com",
        "vxtwitter.com",
        "fixupx.com",
        "twittpr.com",
    }
)

_TOKEN_STRIP_CHARS = "<>()[]\"'.,!?;:"


def _is_supported_x_host(hostname: Optional[str]) -> bool:
    """Return True when parsed hostname matches an allowed X/Twitter domain or subdomain."""
    if not hostname:
        return False
    host = hostname.lower().rstrip(".")
    return any(host == domain or host.endswith(f".{domain}") for domain in SUPPORTED_X_DOMAINS)


def contains_supported_x_url(text: str) -> bool:
    """Return True if text contains a URL whose parsed host belongs to a supported X/Twitter domain."""
    if not text:
        return False

    for token in text.split():
        candidate = token.strip(_TOKEN_STRIP_CHARS)
        if not candidate:
            continue

        if "://" not in candidate:
            if "." not in candidate:
                continue
            candidate = f"https://{candidate}"

        try:
            parsed = urlparse(candidate)
        except ValueError:
            continue

        if parsed.scheme in ("http", "https") and _is_supported_x_host(parsed.hostname):
            return True

    return False


class ThrottlingMiddleware(BaseMiddleware):
    """Prevents spam by enforcing a minimum interval between requests per user."""

    def __init__(self, limit: float = bot_config.rate_limit_seconds):
        self.limit = limit
        self.user_timestamps: Dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or not event.from_user:
            return await handler(event, data)

        user_id = event.from_user.id
        now = time.time()

        if user_id in self.user_timestamps:
            delta = now - self.user_timestamps[user_id]
            if delta < self.limit:
                # User sent message too fast
                # Silently ignore or answer if it contains a supported X/Twitter link
                if event.text and contains_supported_x_url(event.text):
                    await event.reply("⚠️ لطفاً کمی صبر کنید و درخواست‌ها را پشت سر هم ارسال نکنید.")
                return

        self.user_timestamps[user_id] = now
        return await handler(event, data)
