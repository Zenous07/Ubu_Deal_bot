import pytest
from datetime import datetime, timedelta
from app.database import init_db, insert_deal, set_config_value
from app.pipeline.duplicate_checker import is_duplicate_deal

@pytest.fixture
def db_with_deal(tmp_path):
    db_file = tmp_path / "test_dup.db"
    init_db(db_file)
    # Insert a posted deal from 2 hours ago
    insert_deal(
        source_channel="Channel A",
        platform="Amazon India",
        product_name="Sample Headphones",
        price="₹1,499",
        original_price="₹2,999",
        original_url="https://www.amazon.in/dp/B0812345?tag=old-21",
        affiliate_url="https://www.amazon.in/dp/B0812345?tag=mytag-21",
        has_photo=False,
        status="posted",
        created_at=datetime.utcnow() - timedelta(hours=2),
        posted_at=datetime.utcnow() - timedelta(hours=2),
        test_db=db_file,
    )
    return db_file

def test_is_duplicate_deal_detects_within_window(db_with_deal):
    dup_url = "https://www.amazon.in/dp/B0812345?tag=mytag-21"
    assert is_duplicate_deal(dup_url, test_db=db_with_deal) is True

def test_is_duplicate_deal_distinct_url(db_with_deal):
    new_url = "https://www.amazon.in/dp/B0999999?tag=mytag-21"
    assert is_duplicate_deal(new_url, test_db=db_with_deal) is False

def test_is_duplicate_deal_disabled_window(db_with_deal):
    set_config_value("duplicate_window_hours", "0", test_db=db_with_deal)
    dup_url = "https://www.amazon.in/dp/B0812345?tag=mytag-21"
    assert is_duplicate_deal(dup_url, test_db=db_with_deal) is False

def test_is_duplicate_deal_outside_window(tmp_path):
    db_file = tmp_path / "test_dup_old.db"
    init_db(db_file)
    # Insert a deal posted 30 hours ago (beyond 24h default)
    insert_deal(
        source_channel="Channel A",
        platform="Amazon India",
        product_name="Sample Headphones",
        price="₹1,499",
        affiliate_url="https://www.amazon.in/dp/B0812345?tag=mytag-21",
        status="posted",
        created_at=datetime.utcnow() - timedelta(hours=30),
        posted_at=datetime.utcnow() - timedelta(hours=30),
        test_db=db_file,
    )
    dup_url = "https://www.amazon.in/dp/B0812345?tag=mytag-21"
    assert is_duplicate_deal(dup_url, test_db=db_file) is False
