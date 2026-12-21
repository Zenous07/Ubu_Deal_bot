import os
import tempfile
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv  # pip install python-dotenv

# Load .env before Config() is created (real env vars still take priority)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

class Config(BaseModel):
    # Telegram Userbot settings (source channel listener)
    telegram_api_id: Optional[int] = Field(default=None)
    telegram_api_hash: Optional[str] = Field(default=None)
    telegram_phone: Optional[str] = Field(default=None)
    telegram_session_name: str = Field(default="dealbot")

    # Telegram Bot settings (destination channel publisher)
    telegram_bot_token: Optional[str] = Field(default=None)

    # Dashboard settings
    dashboard_host: str = Field(default="127.0.0.1")
    dashboard_port: int = Field(default=8000)
    dashboard_user: Optional[str] = Field(default=None)
    dashboard_password: Optional[str] = Field(default=None)

    # Core bot pipeline parameters
    min_gap_seconds: int = Field(default=30)
    freshness_window_minutes: int = Field(default=10)
    duplicate_window_hours: int = Field(default=24)
    bot_paused: bool = Field(default=False)

    # Storage paths
    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    db_path: Path = Field(default=Path("data/dealbot.db"))
    media_temp_dir: Path = Field(default_factory=lambda: Path(tempfile.gettempdir()) / "dealbot_media")

    def __init__(self, **data):
        super().__init__(**data)
        self._load_from_env()

    def _load_from_env(self):
        if "TELEGRAM_API_ID" in os.environ and os.environ["TELEGRAM_API_ID"].strip():
            try:
                self.telegram_api_id = int(os.environ["TELEGRAM_API_ID"])
            except ValueError:
                pass

        if "TELEGRAM_API_HASH" in os.environ and os.environ["TELEGRAM_API_HASH"].strip():
            self.telegram_api_hash = os.environ["TELEGRAM_API_HASH"].strip()

        if "TELEGRAM_PHONE" in os.environ and os.environ["TELEGRAM_PHONE"].strip():
            self.telegram_phone = os.environ["TELEGRAM_PHONE"].strip()

        if "TELEGRAM_SESSION_NAME" in os.environ and os.environ["TELEGRAM_SESSION_NAME"].strip():
            self.telegram_session_name = os.environ["TELEGRAM_SESSION_NAME"].strip()

        if "TELEGRAM_BOT_TOKEN" in os.environ:
            self.telegram_bot_token = os.environ["TELEGRAM_BOT_TOKEN"].strip() or None

        if "DASHBOARD_HOST" in os.environ and os.environ["DASHBOARD_HOST"].strip():
            self.dashboard_host = os.environ["DASHBOARD_HOST"].strip()

        if "DASHBOARD_PORT" in os.environ and os.environ["DASHBOARD_PORT"].strip():
            try:
                self.dashboard_port = int(os.environ["DASHBOARD_PORT"])
            except ValueError:
                pass

        if "DASHBOARD_USER" in os.environ:
            self.dashboard_user = os.environ["DASHBOARD_USER"].strip() or None

        if "DASHBOARD_PASSWORD" in os.environ:
            self.dashboard_password = os.environ["DASHBOARD_PASSWORD"].strip() or None

        if "MIN_GAP_SECONDS" in os.environ and os.environ["MIN_GAP_SECONDS"].strip():
            try:
                self.min_gap_seconds = int(os.environ["MIN_GAP_SECONDS"])
            except ValueError:
                pass

        if "FRESHNESS_WINDOW_MINUTES" in os.environ and os.environ["FRESHNESS_WINDOW_MINUTES"].strip():
            try:
                self.freshness_window_minutes = int(os.environ["FRESHNESS_WINDOW_MINUTES"])
            except ValueError:
                pass

        if "DUPLICATE_WINDOW_HOURS" in os.environ and os.environ["DUPLICATE_WINDOW_HOURS"].strip():
            try:
                self.duplicate_window_hours = int(os.environ["DUPLICATE_WINDOW_HOURS"])
            except ValueError:
                pass

        if "BOT_PAUSED" in os.environ:
            self.bot_paused = os.environ["BOT_PAUSED"].strip().lower() in ("1", "true", "yes")

        if "DB_PATH" in os.environ and os.environ["DB_PATH"].strip():
            self.db_path = Path(os.environ["DB_PATH"].strip())

        if "MEDIA_TEMP_DIR" in os.environ and os.environ["MEDIA_TEMP_DIR"].strip():
            self.media_temp_dir = Path(os.environ["MEDIA_TEMP_DIR"].strip())

        # Ensure directories exist
        if not self.db_path.is_absolute():
            self.db_path = self.base_dir / self.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.media_temp_dir.mkdir(parents=True, exist_ok=True)


config = Config()
