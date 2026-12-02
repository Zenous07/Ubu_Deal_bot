import asyncio
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Callable, Awaitable, List, Union
from app.models import DealPayload
from app.time_utils import now_ist, to_naive_ist
from app.database import (
    insert_deal,
    get_config_value,
    get_channels,
    add_log,
)
from app.pipeline.formatter import format_deal_message, format_multi_deal_message

class DealQueuePublisher:
    """
    Time-bounded in-memory queue and rate-limited publisher loop.
    Enforces the freshness window (default: 10m) and minimum post gap (default: 30s).
    """

    def __init__(
        self,
        sender_callback: Optional[Callable[[List[str], str, Optional[str]], Awaitable[bool]]] = None,
        db_path: Optional[Union[str, Path]] = None,
        destination_channels: Optional[List[str]] = None,
    ):
        self._queue: asyncio.Queue[DealPayload] = asyncio.Queue()
        self.sender_callback = sender_callback
        self.db_path = db_path
        self.destination_channels = destination_channels or []
        self.last_post_time: float = 0.0
        self._running: bool = False
        self._loop_task: Optional[asyncio.Task] = None

    async def push(self, deal: DealPayload) -> None:
        """Push an incoming deal payload into the in-memory queue."""
        await self._queue.put(deal)

    def queue_size(self) -> int:
        """Current number of deals waiting in memory."""
        return self._queue.qsize()

    async def process_next(self) -> bool:
        """
        Process the next deal on the queue:
        1. Checks pause state
        2. Pops deal from queue
        3. Freshness window check
        4. Rate limit / min gap wait
        5. Formats and dispatches message with optional photo
        6. Cleans up temp media and logs deal to SQLite
        """
        if self._queue.empty():
            return False

        # Check global pause state
        is_paused = get_config_value("bot_paused", db_path=self.db_path, default="false")
        if str(is_paused).strip().lower() in ("1", "true", "yes"):
            # Bot is paused, leave deals in queue
            return False

        deal: DealPayload = await self._queue.get()

        # 1. Freshness Check
        raw_freshness = get_config_value("freshness_window_minutes", db_path=self.db_path, default="10")
        try:
            freshness_mins = int(raw_freshness)
        except (ValueError, TypeError):
            freshness_mins = 10

        age = now_ist() - to_naive_ist(deal.created_at)
        if age > timedelta(minutes=freshness_mins):
            # Discard as stale
            insert_deal(
                source_channel=deal.source_channel,
                platform=deal.platform,
                product_name=deal.product_name,
                price=deal.price,
                original_price=deal.original_price,
                original_url=deal.original_url,
                affiliate_url=deal.affiliate_url,
                has_photo=deal.has_photo,
                status="stale",
                created_at=deal.created_at,
                db_path=self.db_path,
            )
            add_log("WARNING", f"Deal discarded (stale after {age.total_seconds():.0f}s): {deal.product_name or deal.affiliate_url}", db_path=self.db_path)
            self._cleanup_media(deal)
            self._queue.task_done()
            return True

        # 2. Rate Limit (Minimum Gap) Check
        raw_min_gap = get_config_value("min_gap_seconds", db_path=self.db_path, default="30")
        try:
            min_gap = float(raw_min_gap)
        except (ValueError, TypeError):
            min_gap = 30.0

        elapsed = time.time() - self.last_post_time
        if elapsed < min_gap:
            wait_time = min_gap - elapsed
            await asyncio.sleep(wait_time)

        # 3. Format message
        if len(deal.url_replacements) > 1 or len(deal.affiliate_urls) > 1:
            formatted_message = format_multi_deal_message(
                raw_text=deal.raw_text,
                url_replacements=deal.url_replacements,
                unsupported_urls=deal.unsupported_urls,
            )
        else:
            formatted_message = format_deal_message(
                affiliate_url=deal.affiliate_url or deal.original_url or "",
                product_name=deal.product_name,
                price=deal.price,
                original_price=deal.original_price,
            )

        # 4. Determine destination channels
        dests = list(self.destination_channels)
        if not dests:
            # Query enabled destination channels from database
            db_dests = get_channels(direction="destination", enabled_only=True, db_path=self.db_path)
            dests = [c.channel_id for c in db_dests]

        # 5. Dispatch
        success = True
        if self.sender_callback and dests:
            try:
                success = await self.sender_callback(
                    dests,
                    formatted_message,
                    photo_path=deal.photo_path,
                )
            except Exception as e:
                success = False
                add_log("ERROR", f"Failed to send deal to destination: {e}", db_path=self.db_path)

        # 6. Record status in SQLite
        status = "posted" if success else "failed"
        insert_deal(
            source_channel=deal.source_channel,
            platform=deal.platform,
            product_name=deal.product_name,
            price=deal.price,
            original_price=deal.original_price,
            original_url=deal.original_url,
            affiliate_url=deal.affiliate_url,
            has_photo=deal.has_photo,
            status=status,
            created_at=deal.created_at,
            posted_at=now_ist() if success else None,
            extra_affiliate_urls=deal.affiliate_urls if len(deal.affiliate_urls) > 1 else None,
            db_path=self.db_path,
        )

        if success:
            self.last_post_time = time.time()

        # 7. Always clean up temporary photo files
        self._cleanup_media(deal)
        self._queue.task_done()
        return True

    def _cleanup_media(self, deal: DealPayload) -> None:
        """Safely delete downloaded temporary photo if exists."""
        if deal.photo_path:
            try:
                p = Path(deal.photo_path)
                if p.exists() and p.is_file():
                    p.unlink(missing_ok=True)
            except Exception as e:
                add_log("WARNING", f"Failed to clean up media file {deal.photo_path}: {e}", db_path=self.db_path)

    async def start(self) -> None:
        """Start the background publisher loop."""
        self._running = True
        self._loop_task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        """Stop the background publisher loop."""
        self._running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass

    async def _run_loop(self) -> None:
        """Background publisher loop executing every 1s."""
        while self._running:
            try:
                processed = await self.process_next()
                if not processed:
                    await asyncio.sleep(1.0)
            except asyncio.CancelledError:
                break
            except Exception as e:
                add_log("ERROR", f"Publisher loop error: {e}", db_path=self.db_path)
                await asyncio.sleep(2.0)
