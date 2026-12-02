import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Dict, Any, Union
from app.config import config
from app.models import DealRecord, ChannelRecord, AffiliateTagRecord
from app.time_utils import now_ist, to_naive_ist

def _resolve_db_path(db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> Path:
    target = test_db or db_path or config.db_path
    path = Path(target)
    if not path.is_absolute():
        path = config.base_dir / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path

def get_db_connection(db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> sqlite3.Connection:
    target = _resolve_db_path(db_path=db_path, test_db=test_db)
    conn = sqlite3.connect(str(target), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

def init_db(db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        cursor = conn.cursor()

        # Deals table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_channel TEXT,
                platform TEXT,
                product_name TEXT,
                price TEXT,
                original_price TEXT,
                original_url TEXT,
                affiliate_url TEXT,
                has_photo INTEGER DEFAULT 0,
                status TEXT,
                created_at DATETIME,
                posted_at DATETIME
            );
        """)

        # Track all affiliate URLs for multi-link deals for duplicate detection
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS deal_urls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deal_id INTEGER,
                affiliate_url TEXT,
                posted_at DATETIME,
                FOREIGN KEY(deal_id) REFERENCES deals(id) ON DELETE CASCADE
            );
        """)

        # Channels table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                messaging_platform TEXT,
                channel_id TEXT,
                label TEXT,
                direction TEXT,
                enabled INTEGER DEFAULT 1,
                UNIQUE(channel_id, direction)
            );
        """)

        # Migration: if channels table has old channel_id UNIQUE constraint, migrate it
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='channels'")
        tbl_info = cursor.fetchone()
        if tbl_info and "channel_id TEXT UNIQUE" in tbl_info[0]:
            cursor.execute("""
                CREATE TABLE channels_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    messaging_platform TEXT,
                    channel_id TEXT,
                    label TEXT,
                    direction TEXT,
                    enabled INTEGER DEFAULT 1,
                    UNIQUE(channel_id, direction)
                );
            """)
            cursor.execute("INSERT OR IGNORE INTO channels_new SELECT id, messaging_platform, channel_id, label, direction, enabled FROM channels")
            cursor.execute("DROP TABLE channels")
            cursor.execute("ALTER TABLE channels_new RENAME TO channels")

        # Affiliate tags table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS affiliate_tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform_name TEXT,
                domain TEXT UNIQUE,
                param_name TEXT,
                tag_value TEXT,
                enabled INTEGER DEFAULT 1
            );
        """)

        # Config table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            );
        """)

        # Logs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT,
                message TEXT,
                created_at DATETIME
            );
        """)

        # Seed preloaded affiliate tags if empty
        cursor.execute("SELECT COUNT(*) FROM affiliate_tags")
        if cursor.fetchone()[0] == 0:
            preloaded_tags = [
                ("Amazon India", "amazon.in", "tag", "yourtag-21", 1),
                ("Flipkart", "flipkart.com", "affid", "your_affid", 1),
                ("Meesho", "meesho.com", "referral_code", "your_code", 1),
                ("Ajio", "ajio.com", "utm_source", "your_utm", 1),
                ("Myntra", "myntra.com", "ef_id", "your_ef_id", 1),
            ]
            cursor.executemany(
                "INSERT INTO affiliate_tags (platform_name, domain, param_name, tag_value, enabled) VALUES (?, ?, ?, ?, ?)",
                preloaded_tags,
            )

        # Seed default config values if empty
        cursor.execute("SELECT COUNT(*) FROM config")
        if cursor.fetchone()[0] == 0:
            default_configs = [
                ("min_gap_seconds", "30"),
                ("freshness_window_minutes", "10"),
                ("duplicate_window_hours", "24"),
                ("bot_paused", "false"),
            ]
            cursor.executemany(
                "INSERT INTO config (key, value) VALUES (?, ?)",
                default_configs,
            )

    conn.close()

# Config Operations
def get_config_value(key: str, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None, default: Optional[str] = None) -> Optional[str]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else default

def set_config_value(key: str, value: str, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        conn.execute("INSERT INTO config (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.close()

def get_all_config(db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> Dict[str, str]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM config")
    rows = cursor.fetchall()
    conn.close()
    return {row["key"]: row["value"] for row in rows}

# Affiliate Tag Operations
def get_affiliate_tags(db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None, enabled_only: bool = False) -> List[AffiliateTagRecord]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    if enabled_only:
        cursor.execute("SELECT * FROM affiliate_tags WHERE enabled = 1 ORDER BY id ASC")
    else:
        cursor.execute("SELECT * FROM affiliate_tags ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [
        AffiliateTagRecord(
            id=r["id"],
            platform_name=r["platform_name"],
            domain=r["domain"],
            param_name=r["param_name"],
            tag_value=r["tag_value"],
            enabled=bool(r["enabled"]),
        )
        for r in rows
    ]

def add_affiliate_tag(platform_name: str, domain: str, param_name: str, tag_value: str, enabled: bool = True, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> int:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO affiliate_tags (platform_name, domain, param_name, tag_value, enabled)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(domain) DO UPDATE SET platform_name=excluded.platform_name, param_name=excluded.param_name, tag_value=excluded.tag_value, enabled=excluded.enabled""",
            (platform_name.strip(), domain.strip().lower(), param_name.strip(), tag_value.strip(), 1 if enabled else 0),
        )
        tag_id = cursor.lastrowid
    conn.close()
    return tag_id

def update_affiliate_tag(tag_id: int, platform_name: Optional[str] = None, domain: Optional[str] = None, param_name: Optional[str] = None, tag_value: Optional[str] = None, enabled: Optional[bool] = None, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    fields = []
    params = []
    if platform_name is not None:
        fields.append("platform_name = ?")
        params.append(platform_name.strip())
    if domain is not None:
        fields.append("domain = ?")
        params.append(domain.strip().lower())
    if param_name is not None:
        fields.append("param_name = ?")
        params.append(param_name.strip())
    if tag_value is not None:
        fields.append("tag_value = ?")
        params.append(tag_value.strip())
    if enabled is not None:
        fields.append("enabled = ?")
        params.append(1 if enabled else 0)

    if fields:
        params.append(tag_id)
        with conn:
            conn.execute(f"UPDATE affiliate_tags SET {', '.join(fields)} WHERE id = ?", params)
    conn.close()

def toggle_affiliate_tag(tag_id: int, enabled: bool, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        conn.execute("UPDATE affiliate_tags SET enabled = ? WHERE id = ?", (1 if enabled else 0, tag_id))
    conn.close()

def delete_affiliate_tag(tag_id: int, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        conn.execute("DELETE FROM affiliate_tags WHERE id = ?", (tag_id,))
    conn.close()

# Channel Operations
def get_channels(direction: Optional[str] = None, messaging_platform: Optional[str] = None, enabled_only: bool = False, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> List[ChannelRecord]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    query = "SELECT * FROM channels WHERE 1=1"
    params = []
    if direction:
        query += " AND direction = ?"
        params.append(direction)
    if messaging_platform:
        query += " AND messaging_platform = ?"
        params.append(messaging_platform)
    if enabled_only:
        query += " AND enabled = 1"
    query += " ORDER BY id ASC"

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [
        ChannelRecord(
            id=r["id"],
            messaging_platform=r["messaging_platform"],
            channel_id=r["channel_id"],
            label=r["label"],
            direction=r["direction"],
            enabled=bool(r["enabled"]),
        )
        for r in rows
    ]

def add_channel(messaging_platform: str, channel_id: str, label: str, direction: str, enabled: bool = True, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> int:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO channels (messaging_platform, channel_id, label, direction, enabled)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(channel_id, direction) DO UPDATE SET messaging_platform=excluded.messaging_platform, label=excluded.label, enabled=excluded.enabled""",
            (messaging_platform.lower(), str(channel_id).strip(), label.strip(), direction.lower(), 1 if enabled else 0),
        )
        chan_id = cursor.lastrowid
    conn.close()
    return chan_id

def toggle_channel(channel_pk_or_id: Union[int, str], enabled: bool, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        if isinstance(channel_pk_or_id, int):
            conn.execute("UPDATE channels SET enabled = ? WHERE id = ?", (1 if enabled else 0, channel_pk_or_id))
        else:
            conn.execute("UPDATE channels SET enabled = ? WHERE channel_id = ? OR id = ?", (1 if enabled else 0, str(channel_pk_or_id), str(channel_pk_or_id)))
    conn.close()

def delete_channel(channel_pk_or_id: Union[int, str], db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        if isinstance(channel_pk_or_id, int):
            conn.execute("DELETE FROM channels WHERE id = ?", (channel_pk_or_id,))
        else:
            conn.execute("DELETE FROM channels WHERE channel_id = ? OR id = ?", (str(channel_pk_or_id), str(channel_pk_or_id)))
    conn.close()

# Deal Operations
def insert_deal(
    source_channel: str,
    platform: Optional[str] = None,
    product_name: Optional[str] = None,
    price: Optional[str] = None,
    original_price: Optional[str] = None,
    original_url: Optional[str] = None,
    affiliate_url: Optional[str] = None,
    has_photo: bool = False,
    status: str = "pending",
    posted_at: Optional[datetime] = None,
    created_at: Optional[datetime] = None,
    extra_affiliate_urls: Optional[List[str]] = None,
    db_path: Optional[Union[str, Path]] = None,
    test_db: Optional[Union[str, Path]] = None,
) -> int:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    now = to_naive_ist(created_at) if created_at else now_ist()
    posted = to_naive_ist(posted_at) if posted_at else (now if status == "posted" else None)
    with conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO deals (
                source_channel, platform, product_name, price, original_price,
                original_url, affiliate_url, has_photo, status, created_at, posted_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                source_channel,
                platform,
                product_name,
                price,
                original_price,
                original_url,
                affiliate_url,
                1 if has_photo else 0,
                status,
                now.isoformat(),
                posted.isoformat() if posted else None,
            ),
        )
        deal_id = cursor.lastrowid
        if extra_affiliate_urls and status == "posted":
            posted_iso = (posted or now).isoformat()
            cursor.executemany(
                "INSERT INTO deal_urls (deal_id, affiliate_url, posted_at) VALUES (?, ?, ?)",
                [(deal_id, u, posted_iso) for u in extra_affiliate_urls if u],
            )
    conn.close()
    return deal_id

def get_recent_deals(limit: int = 100, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> List[DealRecord]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM deals ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [
        DealRecord(
            id=r["id"],
            source_channel=r["source_channel"],
            platform=r["platform"],
            product_name=r["product_name"],
            price=r["price"],
            original_price=r["original_price"],
            original_url=r["original_url"],
            affiliate_url=r["affiliate_url"],
            has_photo=bool(r["has_photo"]),
            status=r["status"],
            created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else None,
            posted_at=datetime.fromisoformat(r["posted_at"]) if r["posted_at"] else None,
        )
        for r in rows
    ]

def check_duplicate_deal(affiliate_url: str, hours: int = 24, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> bool:
    if hours <= 0:
        return False
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    cutoff = (now_ist() - timedelta(hours=hours)).isoformat()
    # Check if this exact affiliate/canonical URL was posted recently or inserted
    cursor.execute(
        """SELECT (
            SELECT COUNT(*) FROM deals
            WHERE affiliate_url = ?
            AND status = 'posted'
            AND (posted_at >= ? OR created_at >= ?)
        ) + (
            SELECT COUNT(*) FROM deal_urls
            WHERE affiliate_url = ?
            AND posted_at >= ?
        )""",
        (affiliate_url, cutoff, cutoff, affiliate_url, cutoff),
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count > 0

def get_deal_stats(db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> Dict[str, int]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    now = now_ist()
    start_of_today = datetime(now.year, now.month, now.day).isoformat()
    start_of_week = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()

    cursor.execute("SELECT COUNT(*) FROM deals WHERE status = 'posted' AND (posted_at >= ? OR created_at >= ?)", (start_of_today, start_of_today))
    posted_today = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM deals WHERE status = 'posted' AND (posted_at >= ? OR created_at >= ?)", (start_of_week, start_of_week))
    posted_week = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM deals WHERE status = 'posted'")
    posted_all_time = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM deals WHERE status = 'duplicate'")
    duplicates_skipped = cursor.fetchone()[0]

    conn.close()
    return {
        "posted_today": posted_today,
        "posted_week": posted_week,
        "posted_all_time": posted_all_time,
        "duplicates_skipped": duplicates_skipped,
    }

# Logging Operations
def add_log(level: str, message: str, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> None:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    with conn:
        conn.execute(
            "INSERT INTO logs (level, message, created_at) VALUES (?, ?, ?)",
            (level.upper(), message, now_ist().isoformat()),
        )
    conn.close()

def get_recent_logs(limit: int = 20, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    conn = get_db_connection(db_path=db_path, test_db=test_db)
    cursor = conn.cursor()
    cursor.execute("SELECT id, level, message, created_at FROM logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r["id"],
            "level": r["level"],
            "message": r["message"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]
