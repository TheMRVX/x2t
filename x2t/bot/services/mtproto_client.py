"""High-capacity MTProto client for sending files up to 2000 MB (2 GB) with resilient error handling."""

import asyncio
import time
from typing import List, Optional, Union
from pyrogram import Client
from pyrogram.errors import FloodWait
from pyrogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputMediaVideo,
    Message,
)

from x2t.bot.config import bot_config
from x2t.logger import get_logger
from x2t.models import MediaType, PostMediaResult

logger = get_logger("x2t.mtproto")

STARTUP_RETRY_DELAYS = (2.0, 5.0)
RECONNECT_BASE_DELAY = 30.0
RECONNECT_MAX_DELAY = 600.0


class MTProtoClient:
    """Manages raw MTProto connection via Pyrogram for 2GB file transfers."""

    def __init__(self):
        self.app: Optional[Client] = None
        self._is_started = False
        self._enabled = False
        self._lock: Optional[asyncio.Lock] = None
        self._retry_attempt = 0
        self._next_retry_at = 0.0

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def _cleanup_app_locked(self):
        """Stop and clear any existing Pyrogram client instance."""
        if self.app is not None:
            try:
                await self.app.stop()
            except Exception:
                pass
            self.app = None
        self._is_started = False

    async def _connect_locked(self) -> tuple[bool, bool]:
        """Attempt a single MTProto connection. Returns (connected, hit_flood_wait)."""
        await self._cleanup_app_locked()

        logger.info("Initializing MTProto Pyrogram client (2GB direct upload mode)...")
        self.app = Client(
            name="x2t_mtproto_uploader",
            api_id=bot_config.api_id,
            api_hash=bot_config.api_hash,
            bot_token=bot_config.bot_token,
            in_memory=True,
            max_concurrent_transmissions=4,
        )

        try:
            await self.app.start()
            self._is_started = True
            self._retry_attempt = 0
            self._next_retry_at = 0.0
            logger.info("MTProto Pyrogram client successfully connected (2GB upload mode active).")
            return True, False
        except FloodWait as fw:
            await self._cleanup_app_locked()
            wait_seconds = float(fw.value) + 5.0
            self._next_retry_at = time.monotonic() + wait_seconds
            logger.warning(
                f"Telegram MTProto FloodWait: Telegram requires waiting {fw.value}s before establishing MTProto session. "
                "Bot will operate seamlessly via Standard Bot API mode in the meantime."
            )
            return False, True
        except Exception as e:
            await self._cleanup_app_locked()
            self._retry_attempt += 1
            backoff = min(RECONNECT_BASE_DELAY * (2 ** (self._retry_attempt - 1)), RECONNECT_MAX_DELAY)
            self._next_retry_at = time.monotonic() + backoff
            logger.warning(
                f"Could not connect MTProto client: {e}. "
                f"Operating in standard Bot API mode (next reconnect attempt in {int(backoff)}s)."
            )
            return False, False

    async def start(self):
        """Initialize and start Pyrogram MTProto client with bounded startup retries."""
        if not bot_config.has_mtproto:
            return

        self._enabled = True
        async with self._get_lock():
            if self.is_ready():
                return

            max_attempts = len(STARTUP_RETRY_DELAYS) + 1
            for attempt in range(max_attempts):
                connected, hit_flood_wait = await self._connect_locked()
                if connected or hit_flood_wait:
                    return
                if attempt < len(STARTUP_RETRY_DELAYS):
                    delay = STARTUP_RETRY_DELAYS[attempt]
                    logger.info(f"Retrying MTProto startup connection in {delay:.0f}s...")
                    await asyncio.sleep(delay)

    async def ensure_ready(self) -> bool:
        """Return True if MTProto is ready, attempting lazy reconnection if cooldown elapsed."""
        if self.is_ready():
            return True
        if not self._enabled or not bot_config.has_mtproto:
            return False
        if time.monotonic() < self._next_retry_at:
            return False

        async with self._get_lock():
            if self.is_ready():
                return True
            if not self._enabled or not bot_config.has_mtproto:
                return False
            if time.monotonic() < self._next_retry_at:
                return False
            connected, _ = await self._connect_locked()
            return connected

    async def mark_disconnected(self):
        """Reset connection state after a transport failure so subsequent sends can reconnect."""
        async with self._get_lock():
            await self._cleanup_app_locked()

    async def stop(self):
        """Stop Pyrogram MTProto client."""
        self._enabled = False
        async with self._get_lock():
            await self._cleanup_app_locked()

    def is_ready(self) -> bool:
        """Return True if MTProto client is connected and ready."""
        return (
            self._is_started
            and self.app is not None
            and bool(getattr(self.app, "is_connected", True))
        )

    def _convert_reply_markup(self, url: str) -> InlineKeyboardMarkup:
        """Create Pyrogram inline keyboard."""
        return InlineKeyboardMarkup(
            [[InlineKeyboardButton("🔗 مشاهده پست در X", url=url)]]
        )

    async def send_post_media_mtproto(
        self,
        chat_id: Union[int, str],
        result: PostMediaResult,
        caption: Optional[str] = None,
        reply_to_message_id: Optional[int] = None,
        clean_mode: bool = False,
    ) -> List[Message]:
        """Send all post media via MTProto with support for files up to 2000 MB."""
        if not self.is_ready() or not result.items:
            return []

        markup = None if clean_mode else self._convert_reply_markup(result.canonical_url)
        sent_msgs: List[Message] = []
        clean_caption_str = caption or ""

        # Case 1: Single Item
        if len(result.items) == 1:
            item = result.items[0]
            local_path = item.local_path

            if item.type == MediaType.GIF or item.is_gif:
                msg = await self.app.send_animation(
                    chat_id=chat_id,
                    animation=local_path,
                    caption=clean_caption_str,
                    reply_markup=markup,
                    reply_to_message_id=reply_to_message_id,
                )
                sent_msgs.append(msg)
            elif item.type == MediaType.VIDEO:
                msg = await self.app.send_video(
                    chat_id=chat_id,
                    video=local_path,
                    caption=clean_caption_str,
                    width=item.width or 0,
                    height=item.height or 0,
                    duration=int(item.duration_seconds or 0),
                    supports_streaming=True,
                    reply_markup=markup,
                    reply_to_message_id=reply_to_message_id,
                )
                sent_msgs.append(msg)
            else:  # Photo
                msg = await self.app.send_photo(
                    chat_id=chat_id,
                    photo=local_path,
                    caption=clean_caption_str,
                    reply_markup=markup,
                    reply_to_message_id=reply_to_message_id,
                )
                sent_msgs.append(msg)

        # Case 2: Multi-Media Group (2 to 4 items)
        else:
            media_group = []
            for idx, item in enumerate(result.items):
                item_caption = clean_caption_str if idx == 0 else ""
                if item.type == MediaType.PHOTO:
                    media_group.append(
                        InputMediaPhoto(
                            media=item.local_path,
                            caption=item_caption,
                        )
                    )
                else:  # Video or GIF
                    media_group.append(
                        InputMediaVideo(
                            media=item.local_path,
                            caption=item_caption,
                            width=item.width or 0,
                            height=item.height or 0,
                            duration=int(item.duration_seconds or 0),
                            supports_streaming=True,
                        )
                    )

            msgs = await self.app.send_media_group(
                chat_id=chat_id,
                media=media_group,
                reply_to_message_id=reply_to_message_id,
            )
            sent_msgs.extend(msgs)

            # Send inline link button only in standard/full mode
            if not clean_mode and markup:
                btn_msg = await self.app.send_message(
                    chat_id=chat_id,
                    text="🔗 <i>اطلاعات و لینک پست در توییتر:</i>",
                    reply_markup=markup,
                )
                sent_msgs.append(btn_msg)

        return sent_msgs


mtproto_client = MTProtoClient()
