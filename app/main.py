import asyncio
import os
import signal
import sys
from pathlib import Path
from typing import Optional, Callable, Awaitable, List, Union
import uvicorn

from app.config import config
from app.database import (
    init_db,
    insert_deal,
    add_log,
)
from app.models import DealPayload
from app.pipeline.extractor import extract_urls, expand_url
from app.pipeline.platform_detector import detect_platform
from app.pipeline.tag_replacer import replace_affiliate_tag
from app.pipeline.duplicate_checker import is_duplicate_deal
from app.pipeline.parser import parse_product_details
from app.pipeline.queue_publisher import DealQueuePublisher
from app.telegram.client import TelegramBotClient
from app.whatsapp.bridge import WhatsAppBridge
from app.web.server import create_app

class DealBotOrchestrator:
    """Master orchestrator connecting listeners, processing pipeline, publisher, and dashboard."""

    def __init__(
        self,
        db_path: Optional[Union[str, Path]] = None,
        sender_callback: Optional[Callable[[List[str], str, Optional[str]], Awaitable[bool]]] = None,
    ):
        self.db_path = Path(db_path or config.db_path)
        init_db(self.db_path)

        # Telegram Client
        self.telegram_client = TelegramBotClient(
            db_path=self.db_path,
            deal_handler=self.process_incoming_deal,
        )

        # Publisher with sender callback
        effective_sender = sender_callback or self.telegram_client.send_deal
        self.publisher = DealQueuePublisher(
            sender_callback=effective_sender,
            db_path=self.db_path,
        )

        # WhatsApp Bridge
        self.whatsapp_bridge = WhatsAppBridge(
            deal_handler=self.process_incoming_deal,
            db_path=self.db_path,
        )

        self._shutdown_event = asyncio.Event()

    async def process_incoming_deal(self, payload: DealPayload) -> None:
        """
        Execute the 6-stage deal processing pipeline on an incoming message.
        """
        try:
            # Stage 2: URL Extractor & Expander
            urls = extract_urls(payload.raw_text)
            if not urls:
                # Silently ignore messages without product links
                return

            first_url = urls[0]
            payload.original_url = first_url
            expanded_url = await expand_url(first_url)
            payload.expanded_url = expanded_url

            # Stage 3: Platform Detection
            tag_record = detect_platform(expanded_url, db_path=self.db_path)
            if not tag_record:
                # Unsupported platform: log and skip
                payload.status = "unsupported_platform"
                insert_deal(
                    source_channel=payload.source_channel,
                    platform=None,
                    product_name=None,
                    original_url=expanded_url,
                    status="unsupported_platform",
                    created_at=payload.created_at,
                    db_path=self.db_path,
                )
                add_log("INFO", f"Skipped deal with unsupported platform: {expanded_url}", db_path=self.db_path)
                return

            payload.platform = tag_record.platform_name

            # Stage 4: Affiliate Tag Replacement
            tagged_url = replace_affiliate_tag(expanded_url, tag_record)
            payload.affiliate_url = tagged_url

            # Stage 5: Duplicate Check
            if is_duplicate_deal(tagged_url, db_path=self.db_path):
                payload.status = "duplicate"
                insert_deal(
                    source_channel=payload.source_channel,
                    platform=payload.platform,
                    product_name=None,
                    original_url=expanded_url,
                    affiliate_url=tagged_url,
                    status="duplicate",
                    created_at=payload.created_at,
                    db_path=self.db_path,
                )
                add_log("INFO", f"Duplicate deal dropped: {tagged_url}", db_path=self.db_path)
                return

            # Stage 6: Product & Price Parsing
            details = parse_product_details(payload.raw_text)
            payload.product_name = details.get("product_name")
            payload.price = details.get("price")
            payload.original_price = details.get("original_price")

            # Push to rate-limited in-memory publisher queue
            await self.publisher.push(payload)
            add_log("INFO", f"Queued deal: {payload.product_name or payload.affiliate_url}", db_path=self.db_path)

        except Exception as e:
            add_log("ERROR", f"Pipeline error on deal: {e}", db_path=self.db_path)

    async def start(self) -> None:
        """Start all bot background services and the local web dashboard."""
        add_log("INFO", "Starting DealBot services...", db_path=self.db_path)

        # 1. Start publisher loop
        await self.publisher.start()

        # 2. Start Telegram listener if credentials configured
        if config.telegram_api_id and config.telegram_api_hash:
            try:
                await self.telegram_client.start_listening()
                add_log("INFO", "Telegram userbot listener active.", db_path=self.db_path)
            except Exception as e:
                add_log("WARNING", f"Telegram listener could not start (login required): {e}", db_path=self.db_path)
        else:
            add_log("WARNING", "Telegram API credentials not set. Set TELEGRAM_API_ID in .env or run python -m app.telegram.auth", db_path=self.db_path)

        # 3. Start WhatsApp bridge
        try:
            await self.whatsapp_bridge.start()
        except Exception as e:
            add_log("WARNING", f"WhatsApp bridge failed to start: {e}", db_path=self.db_path)

        # 4. Start FastAPI web dashboard server
        app = create_app(db_path=self.db_path)
        server_config = uvicorn.Config(
            app=app,
            host=config.dashboard_host,
            port=config.dashboard_port,
            log_level="info",
            access_log=False,
        )
        server = uvicorn.Server(server_config)

        print(f"\n⚡ DealBot is running!")
        print(f"📊 Dashboard available at: http://{config.dashboard_host}:{config.dashboard_port}")
        print("Press Ctrl+C to stop.\n")

        await server.serve()

    async def stop(self) -> None:
        """Gracefully stop all listeners and publisher loops."""
        add_log("INFO", "Stopping DealBot...", db_path=self.db_path)
        await self.publisher.stop()
        await self.telegram_client.stop()
        await self.whatsapp_bridge.stop()

def main():
    orchestrator = DealBotOrchestrator()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    def handle_signal():
        asyncio.create_task(orchestrator.stop())
        loop.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, handle_signal)
        except (NotImplementedError, AttributeError):
            # Windows signals
            pass

    try:
        loop.run_until_complete(orchestrator.start())
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        loop.run_until_complete(orchestrator.stop())
        loop.close()

if __name__ == "__main__":
    main()
