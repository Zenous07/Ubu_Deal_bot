import asyncio
import pytest
from datetime import datetime, timedelta
from app.database import init_db, get_recent_deals, set_config_value, add_channel
from app.models import DealPayload
from app.main import DealBotOrchestrator

@pytest.fixture
def e2e_db(tmp_path):
    db_file = tmp_path / "test_e2e.db"
    init_db(db_file)
    add_channel("telegram", "-100777", "My Destination Channel", "destination", test_db=db_file)
    return db_file

@pytest.mark.asyncio
async def test_end_to_end_deal_flow(e2e_db, monkeypatch):
    sent_deals = []

    async def mock_sender(dests, text, photo_path=None):
        sent_deals.append({"destinations": dests, "text": text, "photo_path": photo_path})
        return True

    # Fast gap for test execution
    set_config_value("min_gap_seconds", "0", test_db=e2e_db)

    # Mock expand_url to return expanded Amazon URL
    async def mock_expand_url(url, *args, **kwargs):
        if "amzn.to/boatdeal" in url:
            return "https://www.amazon.in/dp/B08BOAT?tag=otheraff-21"
        return url

    monkeypatch.setattr("app.main.expand_url", mock_expand_url)

    orchestrator = DealBotOrchestrator(db_path=e2e_db, sender_callback=mock_sender)

    # 1. Incoming Deal 1: Amazon deal
    deal1 = DealPayload(
        source_channel="Top Loot Channel",
        raw_text="boAt Rockerz 255 Pro+\n₹999  MRP ₹1,999\nhttps://amzn.to/boatdeal",
    )
    await orchestrator.process_incoming_deal(deal1)
    await orchestrator.publisher.process_next()

    assert len(sent_deals) == 1
    assert "boAt Rockerz 255 Pro+" in sent_deals[0]["text"]
    assert "tag=yourtag-21" in sent_deals[0]["text"]
    assert "₹999  ~~₹1,999~~" in sent_deals[0]["text"]

    deals = get_recent_deals(test_db=e2e_db)
    assert any(d.status == "posted" and d.platform == "Amazon India" for d in deals)

    # 2. Duplicate Check: Same deal arriving again
    deal1_duplicate = DealPayload(
        source_channel="Another Loot Group",
        raw_text="boAt Rockerz 255 Pro+\n₹999\nhttps://amzn.to/boatdeal",
    )
    await orchestrator.process_incoming_deal(deal1_duplicate)

    deals = get_recent_deals(test_db=e2e_db)
    assert any(d.status == "duplicate" for d in deals)
    # The duplicate should NOT be sent to destination channel
    assert len(sent_deals) == 1

    # 3. Unsupported Platform: Unknown domain
    deal_unsupported = DealPayload(
        source_channel="Spam Channel",
        raw_text="Random Product ₹499 https://unknown-store-india.com/item",
    )
    await orchestrator.process_incoming_deal(deal_unsupported)

    deals = get_recent_deals(test_db=e2e_db)
    assert any(d.status == "unsupported_platform" for d in deals)
    assert len(sent_deals) == 1
