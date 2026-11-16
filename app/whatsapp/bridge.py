import asyncio
import base64
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Optional, Callable, Awaitable, Union
from app.config import config
from app.database import get_channels, add_log
from app.models import DealPayload

class WhatsAppBridge:
    """Subprocess manager and line-based JSON pipe reader for whatsapp-web.js."""

    def __init__(
        self,
        deal_handler: Optional[Callable[[DealPayload], Awaitable[None]]] = None,
        db_path: Optional[Union[str, Path]] = None,
        media_dir: Optional[Union[str, Path]] = None,
    ):
        self.deal_handler = deal_handler
        self.db_path = db_path
        self.media_dir = Path(media_dir or config.media_temp_dir)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.process: Optional[asyncio.subprocess.Process] = None
        self._running: bool = False
        self._reader_task: Optional[asyncio.Task] = None

    async def handle_stdout_line(self, line_text: str) -> None:
        """Parse a single JSON line received from Node.js and forward to deal handler."""
        line = line_text.strip()
        if not line or not line.startswith("{") or not line.endswith("}"):
            return

        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return

        if data.get("platform") != "whatsapp":
            return

        source_jid = data.get("source", "")
        source_name = data.get("source_name", "WhatsApp Group")
        text = data.get("text", "")

        # If configured channels are present in SQLite, check if source is enabled
        if self.db_path:
            enabled_sources = get_channels(
                direction="source",
                messaging_platform="whatsapp",
                enabled_only=True,
                db_path=self.db_path,
            )
            if enabled_sources:
                matching = [c for c in enabled_sources if c.channel_id.strip() == source_jid.strip()]
                if not matching:
                    # Not in configured sources list
                    return
                source_name = matching[0].label or source_name

        has_media = bool(data.get("has_media"))
        photo_path = None

        if has_media and data.get("media_base64"):
            try:
                ext = ".jpg"
                mimetype = data.get("mimetype", "")
                if "png" in mimetype:
                    ext = ".png"
                elif "webp" in mimetype:
                    ext = ".webp"

                filename = f"wa_{uuid.uuid4().hex[:8]}{ext}"
                file_path = self.media_dir / filename
                img_bytes = base64.b64decode(data["media_base64"])
                file_path.write_bytes(img_bytes)
                photo_path = str(file_path)
            except Exception as e:
                add_log("WARNING", f"Failed to decode WhatsApp image: {e}", db_path=self.db_path)
                has_media = False

        payload = DealPayload(
            source_channel=source_name,
            raw_text=text,
            has_photo=has_media,
            photo_path=photo_path,
        )

        if self.deal_handler:
            await self.deal_handler(payload)

    async def start(self) -> None:
        """Start the Node.js listener subprocess and line reader task."""
        node_bin = shutil.which("node")
        if not node_bin:
            add_log("WARNING", "Node.js executable not found in PATH; WhatsApp listener disabled.", db_path=self.db_path)
            return

        script_path = Path(__file__).parent / "listener.js"
        if not script_path.exists():
            add_log("WARNING", f"WhatsApp listener script not found at {script_path}", db_path=self.db_path)
            return

        self._running = True
        try:
            self.process = await asyncio.create_subprocess_exec(
                node_bin,
                str(script_path),
                cwd=str(Path(__file__).parent),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._reader_task = asyncio.create_task(self._read_stream())
            add_log("INFO", "WhatsApp listener process started.", db_path=self.db_path)
        except Exception as e:
            add_log("ERROR", f"Failed to start WhatsApp listener subprocess: {e}", db_path=self.db_path)

    async def _read_stream(self) -> None:
        """Continuously read stdout lines from the Node.js process."""
        if not self.process or not self.process.stdout:
            return

        while self._running:
            line_bytes = await self.process.stdout.readline()
            if not line_bytes:
                break
            line_str = line_bytes.decode("utf-8", errors="replace")
            await self.handle_stdout_line(line_str)

    async def stop(self) -> None:
        """Terminate the Node.js process."""
        self._running = False
        if self._reader_task:
            self._reader_task.cancel()
        if self.process:
            try:
                self.process.terminate()
                await self.process.wait()
            except Exception:
                pass
