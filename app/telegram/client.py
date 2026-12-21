import asyncio
import uuid
from pathlib import Path
from typing import Optional, List, Callable, Awaitable, Union, Any
import httpx
from telethon import TelegramClient, events
from app.config import config
from app.database import get_channels, add_log
from app.models import DealPayload
from app.pipeline.formatter import trim_caption

def normalize_telegram_target(target: Union[str, int]) -> Union[str, int]:
    """Normalize Telegram target to int (-100...) or @username."""
    t = str(target).strip()
    if t.startswith("@"):
        return t
    clean = t.lstrip("-")
    if clean.isdigit():
        if t.startswith("-100"):
            return int(t)
        return int(f"-100{clean}")
    return t

class TelegramBotClient:
    """Telethon Userbot listener for source channels + Telegram Bot API sender for destination channels."""

    def __init__(
        self,
        db_path: Optional[Union[str, Path]] = None,
        client: Optional[Any] = None,
        deal_handler: Optional[Callable[[DealPayload], Awaitable[None]]] = None,
        bot_token: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        self.db_path = db_path
        self.deal_handler = deal_handler
        self.bot_token = bot_token
        self._http_client = http_client
        self._custom_client = client is not None
        self._listener_task: Optional[asyncio.Task] = None

        if client is not None:
            self.client = client
        elif config.telegram_api_id and config.telegram_api_hash:
            session_file = Path(config.base_dir) / f"{config.telegram_session_name}.session"
            self.client = TelegramClient(
                str(session_file),
                config.telegram_api_id,
                config.telegram_api_hash,
            )
        else:
            self.client = None

    async def _post_bot_request(
        self,
        http: httpx.AsyncClient,
        base_url: str,
        dest_target: Union[str, int],
        text: str,
        photo_path: Optional[str] = None,
    ) -> httpx.Response:
        """Send a single Bot API sendPhoto or sendMessage request."""
        if photo_path and Path(photo_path).exists():
            caption = trim_caption(text)
            with open(photo_path, "rb") as photo_file:
                return await http.post(
                    f"{base_url}/sendPhoto",
                    data={"chat_id": str(dest_target), "caption": caption},
                    files={"photo": (Path(photo_path).name, photo_file)},
                )
        return await http.post(
            f"{base_url}/sendMessage",
            json={"chat_id": dest_target, "text": text},
        )

    async def send_deal(
        self,
        destinations: List[str],
        text: str,
        photo_path: Optional[str] = None,
        max_retries: int = 3,
    ) -> bool:
        """
        Send a formatted deal (text and optional photo) to destination channels as a Telegram Bot.
        Handles Telegram Bot API 429 rate limits automatically.
        """
        if not destinations:
            add_log("WARNING", "No destination channels configured to send deal", db_path=self.db_path)
            return False

        bot_token = self.bot_token if self.bot_token is not None else config.telegram_bot_token
        if not bot_token:
            add_log("WARNING", "Cannot send deal: TELEGRAM_BOT_TOKEN is not configured", db_path=self.db_path)
            return False

        base_url = f"https://api.telegram.org/bot{bot_token}"
        any_success = False

        async def _dispatch_all(http: httpx.AsyncClient) -> bool:
            sent_any = False
            for dest in destinations:
                dest_target = normalize_telegram_target(dest)
                for _attempt in range(max_retries):
                    try:
                        response = await self._post_bot_request(
                            http, base_url, dest_target, text, photo_path
                        )
                        try:
                            data = response.json()
                        except Exception:
                            data = {}

                        if response.status_code == 429:
                            wait_seconds = data.get("parameters", {}).get("retry_after", 10) or 10
                            add_log(
                                "WARNING",
                                f"Telegram Bot API rate limit: sleeping {wait_seconds}s before retrying",
                                db_path=self.db_path,
                            )
                            await asyncio.sleep(wait_seconds)
                            continue

                        if not response.is_success or not data.get("ok", True):
                            err_desc = data.get("description") or response.text
                            add_log(
                                "ERROR",
                                f"Failed to send deal to {dest} via bot: {err_desc}",
                                db_path=self.db_path,
                            )
                            break

                        sent_any = True
                        break
                    except Exception as e:
                        add_log("ERROR", f"Failed to send deal to {dest} via bot: {e}", db_path=self.db_path)
                        break
            return sent_any

        if self._http_client is not None:
            any_success = await _dispatch_all(self._http_client)
        else:
            async with httpx.AsyncClient(timeout=30.0) as http:
                any_success = await _dispatch_all(http)

        return any_success

    async def start_listening(self) -> None:
        """Connect the client, register message event listeners, and run Telethon's update loop as a background task."""
        if not self.client:
            add_log("WARNING", "Cannot start Telegram listener: client not configured", db_path=self.db_path)
            return

        if not self._custom_client:
            await self.client.start(phone=config.telegram_phone)

        @self.client.on(events.NewMessage)
        async def on_new_message(event):
            try:
                source_channels = get_channels(
                    direction="source",
                    messaging_platform="telegram",
                    enabled_only=True,
                    db_path=self.db_path,
                )
                if not source_channels:
                    return

                chat = await event.get_chat()
                chat_id = str(event.chat_id or getattr(chat, "id", ""))
                raw_id = str(getattr(chat, "id", ""))
                chat_username = getattr(chat, "username", "") or ""
                chat_title = getattr(chat, "title", "") or chat_username or chat_id

                norm_chat_id = str(normalize_telegram_target(chat_id))
                norm_raw_id = str(normalize_telegram_target(raw_id)) if raw_id else norm_chat_id

                matching_source = None
                for src in source_channels:
                    norm_src_id = str(normalize_telegram_target(src.channel_id))
                    src_username = src.channel_id.strip().lstrip("@").lower()
                    if (
                        norm_src_id in (norm_chat_id, norm_raw_id)
                        or (chat_username and src_username == chat_username.lower())
                    ):
                        matching_source = src
                        break

                if not matching_source:
                    return

                add_log("INFO", f"Intercepted message in source channel '{matching_source.label}' ({chat_title})", db_path=self.db_path)

                text = event.raw_text or ""
                if not text.strip():
                    return

                photo_path = None
                has_photo = bool(event.photo or (event.media and hasattr(event.media, "photo")))
                if has_photo:
                    temp_name = f"deal_{uuid.uuid4().hex[:8]}.jpg"
                    dest_file = config.media_temp_dir / temp_name
                    downloaded = await event.download_media(file=str(dest_file))
                    if downloaded:
                        photo_path = str(downloaded)

                payload = DealPayload(
                    source_channel=matching_source.label or chat_title,
                    raw_text=text,
                    has_photo=has_photo,
                    photo_path=photo_path,
                )

                if self.deal_handler:
                    await self.deal_handler(payload)

            except Exception as e:
                add_log("ERROR", f"Error handling Telegram message: {e}", db_path=self.db_path)

        # Run Telethon's internal update receiver as a background asyncio task
        # so it works concurrently with uvicorn instead of blocking it.
        self._listener_task = asyncio.create_task(self.client.run_until_disconnected())

    async def stop(self) -> None:
        """Disconnect Telegram client and cancel listener task."""
        try:
            if self._listener_task and not self._listener_task.done():
                self._listener_task.cancel()
                try:
                    await self._listener_task
                except (asyncio.CancelledError, Exception):
                    pass
        except Exception:
            pass
        try:
            if self.client and hasattr(self.client, "disconnect"):
                await self.client.disconnect()
        except Exception:
            pass
