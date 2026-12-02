import asyncio
from datetime import datetime, timedelta
from pathlib import Path
import pytest
from app.database import init_db, get_recent_deals, get_config_value, set_config_value
from app.models import DealPayload
from app.pipeline.queue_publisher import DealQueuePublisher

@pytest.fixture
def pub_db(tmp_path):
    db_file = tmp_path / "test_pub.db"
    init_db(db_file)
    return db_file

@pytest.mark.asyncio
async def test_queue_publish_normal_flow(pub_db, tmp_path):
    sent_posts = []

    async def mock_sender(dest_channels, text, photo_path=None):
        sent_posts.append({"channels": dest_channels, "text": text, "photo_path": photo_path})
        return True

    # Use a tiny gap for fast testing
    set_config_value("min_gap_seconds", "0", test_db=pub_db)

    publisher = DealQueuePublisher(
        sender_callback=mock_sender,
        db_path=pub_db,
        destination_channels=["@my_dest_channel"],
    )

    payload = DealPayload(
        source_channel="Loot Source",
        raw_text="boAt Rockerz 255 Pro+\n₹999  MRP ₹1,999\nhttps://amzn.to/abc",
        product_name="boAt Rockerz 255 Pro+",
        price="₹999",
        original_price="₹1,999",
        original_url="https://www.amazon.in/dp/B08XYZ?tag=old-21",
        affiliate_url="https://www.amazon.in/dp/B08XYZ?tag=mytag-21",
        platform="Amazon India",
        has_photo=False,
    )

    await publisher.push(payload)
    assert publisher.queue_size() == 1

    # Process one deal
    processed = await publisher.process_next()
    assert processed is True
    assert publisher.queue_size() == 0
    assert len(sent_posts) == 1
    assert "boAt Rockerz 255 Pro+" in sent_posts[0]["text"]
    assert "mytag-21" in sent_posts[0]["text"]

    # Verify recorded in DB as 'posted'
    deals = get_recent_deals(limit=10, test_db=pub_db)
    assert len(deals) == 1
    assert deals[0].status == "posted"

@pytest.mark.asyncio
async def test_queue_discards_stale_deals(pub_db):
    sent_posts = []

    async def mock_sender(dest_channels, text, photo_path=None):
        sent_posts.append(text)
        return True

    publisher = DealQueuePublisher(
        sender_callback=mock_sender,
        db_path=pub_db,
        destination_channels=["@my_dest_channel"],
    )

    from app.time_utils import now_ist
    # Payload created 15 minutes ago (exceeds default 10m freshness window)
    old_time = now_ist() - timedelta(minutes=15)
    payload = DealPayload(
        source_channel="Loot Source",
        raw_text="Stale item\n₹100\nhttps://amzn.to/abc",
        product_name="Stale item",
        price="₹100",
        affiliate_url="https://www.amazon.in/dp/B08OLD?tag=mytag-21",
        platform="Amazon India",
        created_at=old_time,
    )

    await publisher.push(payload)
    processed = await publisher.process_next()
    assert processed is True
    # Should not have sent anything
    assert len(sent_posts) == 0

    # Recorded in DB as 'stale'
    deals = get_recent_deals(limit=10, test_db=pub_db)
    assert len(deals) == 1
    assert deals[0].status == "stale"

@pytest.mark.asyncio
async def test_queue_cleans_up_photo_file(pub_db, tmp_path):
    photo_file = tmp_path / "temp_product.jpg"
    photo_file.write_bytes(b"dummy image bytes")

    sent_photos = []

    async def mock_sender(dest_channels, text, photo_path=None):
        sent_photos.append(photo_path)
        return True

    set_config_value("min_gap_seconds", "0", test_db=pub_db)
    publisher = DealQueuePublisher(
        sender_callback=mock_sender,
        db_path=pub_db,
        destination_channels=["@my_dest_channel"],
    )

    payload = DealPayload(
        source_channel="Loot Source",
        raw_text="Photo Deal\n₹500\nhttps://amzn.to/abc",
        product_name="Photo Deal",
        price="₹500",
        affiliate_url="https://www.amazon.in/dp/B08PIC?tag=mytag-21",
        platform="Amazon India",
        has_photo=True,
        photo_path=str(photo_file),
    )

    await publisher.push(payload)
    await publisher.process_next()

    assert len(sent_photos) == 1
    # File must be deleted after send
    assert not photo_file.exists()
