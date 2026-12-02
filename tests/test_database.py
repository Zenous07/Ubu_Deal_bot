import sqlite3
import pytest
from pathlib import Path
from app.database import (
    init_db,
    get_db_connection,
    get_config_value,
    set_config_value,
    get_all_config,
    get_affiliate_tags,
    add_affiliate_tag,
    update_affiliate_tag,
    toggle_affiliate_tag,
    delete_affiliate_tag,
    get_channels,
    add_channel,
    toggle_channel,
    delete_channel,
    insert_deal,
    get_recent_deals,
    get_deal_stats,
    add_log,
    get_recent_logs,
)
from app.models import DealRecord, ChannelRecord, AffiliateTagRecord

@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_dealbot.db"
    init_db(db_file)
    return db_file

def test_init_db_creates_tables_and_seeds_defaults(test_db):
    conn = get_db_connection(test_db)
    cursor = conn.cursor()

    # Check tables exist
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = {row[0] for row in cursor.fetchall()}
    assert {"deals", "channels", "affiliate_tags", "config", "logs"}.issubset(tables)

    # Check default preloaded affiliate tags
    tags = get_affiliate_tags(test_db)
    assert len(tags) >= 5
    domains = {t.domain for t in tags}
    assert "amazon.in" in domains
    assert "flipkart.com" in domains
    assert "meesho.com" in domains
    assert "ajio.com" in domains
    assert "myntra.com" in domains

    # Check default config seeded
    assert get_config_value("min_gap_seconds", test_db) == "30"
    assert get_config_value("freshness_window_minutes", test_db) == "10"
    assert get_config_value("duplicate_window_hours", test_db) == "24"
    assert get_config_value("bot_paused", test_db) == "false"
    conn.close()

def test_config_crud(test_db):
    set_config_value("min_gap_seconds", "45", test_db)
    assert get_config_value("min_gap_seconds", test_db) == "45"

    all_cfg = get_all_config(test_db)
    assert all_cfg["min_gap_seconds"] == "45"
    assert all_cfg["freshness_window_minutes"] == "10"

def test_affiliate_tags_crud(test_db):
    new_tag_id = add_affiliate_tag(
        platform_name="Nykaa",
        domain="nykaa.com",
        param_name="utm_source",
        tag_value="my_nykaa_tag",
        test_db=test_db,
    )
    assert new_tag_id > 0

    tags = get_affiliate_tags(test_db)
    nykaa = next(t for t in tags if t.domain == "nykaa.com")
    assert nykaa.platform_name == "Nykaa"
    assert nykaa.enabled is True

    # Toggle off
    toggle_affiliate_tag(nykaa.id, False, test_db)
    tags_after = get_affiliate_tags(test_db)
    nykaa_after = next(t for t in tags_after if t.domain == "nykaa.com")
    assert nykaa_after.enabled is False

    # Update
    update_affiliate_tag(nykaa.id, tag_value="updated_nykaa_tag", test_db=test_db)
    tags_updated = get_affiliate_tags(test_db)
    nykaa_updated = next(t for t in tags_updated if t.domain == "nykaa.com")
    assert nykaa_updated.tag_value == "updated_nykaa_tag"

    # Delete
    delete_affiliate_tag(nykaa.id, test_db)
    tags_final = get_affiliate_tags(test_db)
    assert not any(t.domain == "nykaa.com" for t in tags_final)

def test_channels_crud(test_db):
    chan_id = add_channel(
        messaging_platform="telegram",
        channel_id="-100123456789",
        label="Top Loot Deals",
        direction="source",
        test_db=test_db,
    )
    assert chan_id > 0

    chans = get_channels(direction="source", test_db=test_db)
    assert len(chans) == 1
    assert chans[0].label == "Top Loot Deals"
    assert chans[0].enabled is True

    # Toggle
    toggle_channel(chan_id, False, test_db)
    chans_after = get_channels(direction="source", test_db=test_db)
    assert chans_after[0].enabled is False

    # Delete
    delete_channel(chan_id, test_db)
    assert len(get_channels(direction="source", test_db=test_db)) == 0

def test_deals_crud_and_stats(test_db):
    deal_id = insert_deal(
        source_channel="Top Loot Deals",
        platform="Amazon",
        product_name="boAt Rockerz 255 Pro+",
        price="₹999",
        original_price="₹1,999",
        original_url="https://www.amazon.in/dp/B08XYZ?tag=old-21",
        affiliate_url="https://www.amazon.in/dp/B08XYZ?tag=mytag-21",
        has_photo=True,
        status="posted",
        test_db=test_db,
    )
    assert deal_id > 0

    deals = get_recent_deals(limit=10, test_db=test_db)
    assert len(deals) == 1
    assert deals[0].product_name == "boAt Rockerz 255 Pro+"
    assert deals[0].status == "posted"

    # Insert a duplicate deal
    insert_deal(
        source_channel="Loot2",
        platform="Amazon",
        product_name="boAt Rockerz 255 Pro+",
        price="₹999",
        original_price="₹1,999",
        original_url="https://www.amazon.in/dp/B08XYZ?tag=other-21",
        affiliate_url="https://www.amazon.in/dp/B08XYZ?tag=mytag-21",
        has_photo=False,
        status="duplicate",
        test_db=test_db,
    )

    stats = get_deal_stats(test_db)
    assert stats["posted_today"] == 1
    assert stats["posted_week"] == 1
    assert stats["posted_all_time"] == 1
    assert stats["duplicates_skipped"] == 1

def test_logs(test_db):
    add_log(level="ERROR", message="Test error connection failed", test_db=test_db)
    logs = get_recent_logs(limit=20, test_db=test_db)
    assert len(logs) == 1
    assert logs[0]["level"] == "ERROR"
    assert "Test error" in logs[0]["message"]


def test_ist_timestamps(test_db):
    from datetime import datetime, timedelta, timezone
    from app.time_utils import now_ist, to_naive_ist, IST

    before_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    ist_now = now_ist()
    after_utc = datetime.now(timezone.utc).replace(tzinfo=None)

    assert ist_now.tzinfo is None
    assert before_utc + timedelta(hours=5, minutes=29) <= ist_now <= after_utc + timedelta(hours=5, minutes=31)

    aware_utc = datetime(2026, 12, 2, 15, 0, 0, tzinfo=timezone.utc)
    assert to_naive_ist(aware_utc) == datetime(2026, 12, 2, 20, 30, 0)
    assert to_naive_ist(datetime(2026, 12, 2, 20, 30, 0)) == datetime(2026, 12, 2, 20, 30, 0)
    assert IST.utcoffset(None) == timedelta(hours=5, minutes=30)
