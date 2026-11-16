import pytest
from unittest.mock import AsyncMock, MagicMock
from app.database import init_db, add_channel
from app.models import DealPayload
from app.telegram.client import TelegramBotClient

@pytest.fixture
def tg_db(tmp_path):
    db_file = tmp_path / "test_tg.db"
    init_db(db_file)
    add_channel("telegram", "-100222222", "My Channel", "destination", test_db=db_file)
    return db_file

@pytest.mark.asyncio
async def test_telegram_client_send_deal_text(tg_db):
    mock_telethon = AsyncMock()
    mock_telethon.send_message = AsyncMock(return_value=True)

    client = TelegramBotClient(db_path=tg_db, client=mock_telethon)
    success = await client.send_deal(
        destinations=["-100222222"],
        text="Sample deal text",
        photo_path=None,
    )

    assert success is True
    # Telethon handles numeric ID as int
    mock_telethon.send_message.assert_called_once_with(-100222222, "Sample deal text")

@pytest.mark.asyncio
async def test_telegram_client_send_deal_with_photo(tg_db, tmp_path):
    mock_telethon = AsyncMock()
    mock_telethon.send_file = AsyncMock(return_value=True)

    test_img = tmp_path / "test.jpg"
    test_img.write_bytes(b"dummy image")

    client = TelegramBotClient(db_path=tg_db, client=mock_telethon)
    success = await client.send_deal(
        destinations=["-100222222"],
        text="Sample caption",
        photo_path=str(test_img),
    )

    assert success is True
    mock_telethon.send_file.assert_called_once_with(-100222222, str(test_img), caption="Sample caption")

@pytest.mark.asyncio
async def test_telegram_client_handles_floodwait(tg_db, monkeypatch):
    from telethon.errors import FloodWaitError
    mock_telethon = AsyncMock()

    call_count = 0
    async def mock_send(dest, text):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise FloodWaitError(request=None, capture=0)
        return True

    mock_telethon.send_message = mock_send

    client = TelegramBotClient(db_path=tg_db, client=mock_telethon)
    monkeypatch.setattr("asyncio.sleep", AsyncMock())

    success = await client.send_deal(
        destinations=["-100222222"],
        text="Rate limited deal",
    )
    assert success is True
    assert call_count == 2
