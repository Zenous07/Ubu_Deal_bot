import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock
import httpx
from app.database import init_db, add_channel
from app.models import DealPayload
from app.telegram.client import TelegramBotClient


@pytest.fixture
def tg_db(tmp_path):
    db_file = tmp_path / "test_tg.db"
    init_db(db_file)
    add_channel("telegram", "-100222222", "My Channel", "destination", test_db=db_file)
    add_channel("telegram", "-100111111", "Source Loot", "source", test_db=db_file)
    return db_file


def _mock_http_response(status_code=200, json_data=None):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.is_success = 200 <= status_code < 300
    payload = json_data if json_data is not None else {"ok": True, "result": {}}
    resp.json.return_value = payload
    resp.text = str(payload)
    return resp


@pytest.mark.asyncio
async def test_telegram_client_send_deal_text(tg_db):
    mock_http = AsyncMock(spec=httpx.AsyncClient)
    mock_http.post = AsyncMock(return_value=_mock_http_response(200, {"ok": True}))

    client = TelegramBotClient(
        db_path=tg_db,
        bot_token="12345:TEST_TOKEN",
        http_client=mock_http,
    )
    success = await client.send_deal(
        destinations=["-100222222"],
        text="Sample deal text",
        photo_path=None,
    )

    assert success is True
    mock_http.post.assert_called_once_with(
        "https://api.telegram.org/bot12345:TEST_TOKEN/sendMessage",
        json={"chat_id": -100222222, "text": "Sample deal text"},
    )


@pytest.mark.asyncio
async def test_telegram_client_send_deal_with_photo(tg_db, tmp_path):
    mock_http = AsyncMock(spec=httpx.AsyncClient)
    mock_http.post = AsyncMock(return_value=_mock_http_response(200, {"ok": True}))

    test_img = tmp_path / "test.jpg"
    test_img.write_bytes(b"dummy image")

    client = TelegramBotClient(
        db_path=tg_db,
        bot_token="12345:TEST_TOKEN",
        http_client=mock_http,
    )
    success = await client.send_deal(
        destinations=["-100222222"],
        text="Sample caption",
        photo_path=str(test_img),
    )

    assert success is True
    mock_http.post.assert_called_once()
    call_args = mock_http.post.call_args
    assert call_args.args[0] == "https://api.telegram.org/bot12345:TEST_TOKEN/sendPhoto"
    assert call_args.kwargs["data"] == {"chat_id": "-100222222", "caption": "Sample caption"}
    assert "photo" in call_args.kwargs["files"]


@pytest.mark.asyncio
async def test_telegram_client_handles_rate_limit(tg_db, monkeypatch):
    mock_http = AsyncMock(spec=httpx.AsyncClient)
    call_count = 0

    async def mock_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _mock_http_response(
                429,
                {"ok": False, "error_code": 429, "parameters": {"retry_after": 1}},
            )
        return _mock_http_response(200, {"ok": True})

    mock_http.post = mock_post
    monkeypatch.setattr("asyncio.sleep", AsyncMock())

    client = TelegramBotClient(
        db_path=tg_db,
        bot_token="12345:TEST_TOKEN",
        http_client=mock_http,
    )
    success = await client.send_deal(
        destinations=["-100222222"],
        text="Rate limited deal",
    )

    assert success is True
    assert call_count == 2


@pytest.mark.asyncio
async def test_telegram_client_trims_long_photo_caption_keeping_link(tg_db, tmp_path):
    mock_http = AsyncMock(spec=httpx.AsyncClient)
    mock_http.post = AsyncMock(return_value=_mock_http_response(200, {"ok": True}))

    test_img = tmp_path / "test.jpg"
    test_img.write_bytes(b"dummy image")

    link = "https://www.amazon.in/dp/B0LONG123?tag=mytag-21"
    long_text = ("Very long product description " * 50) + f"\n🛒 Buy now → {link}"

    client = TelegramBotClient(
        db_path=tg_db,
        bot_token="12345:TEST_TOKEN",
        http_client=mock_http,
    )
    success = await client.send_deal(
        destinations=["-100222222"],
        text=long_text,
        photo_path=str(test_img),
    )

    assert success is True
    mock_http.post.assert_called_once()
    sent_caption = mock_http.post.call_args.kwargs["data"]["caption"]
    assert len(sent_caption.encode("utf-16-le")) // 2 <= 1024
    assert link in sent_caption


@pytest.mark.asyncio
async def test_telegram_client_requires_bot_token_never_sends_as_user(tg_db):
    mock_telethon = AsyncMock()
    mock_telethon.send_message = AsyncMock(return_value=True)

    client = TelegramBotClient(
        db_path=tg_db,
        client=mock_telethon,
        bot_token="",
    )
    success = await client.send_deal(
        destinations=["-100222222"],
        text="Should not send as user",
    )

    assert success is False
    mock_telethon.send_message.assert_not_called()


@pytest.mark.asyncio
async def test_telegram_client_reads_source_via_telethon(tg_db):
    registered_handlers = []
    mock_telethon = MagicMock()

    def fake_on(event_builder):
        def decorator(fn):
            registered_handlers.append(fn)
            return fn
        return decorator

    mock_telethon.on = fake_on
    mock_telethon.run_until_disconnected = AsyncMock(return_value=None)
    mock_telethon.disconnect = AsyncMock(return_value=None)

    received_payloads = []

    async def on_deal(payload: DealPayload):
        received_payloads.append(payload)

    client = TelegramBotClient(
        db_path=tg_db,
        client=mock_telethon,
        deal_handler=on_deal,
        bot_token="12345:TEST_TOKEN",
    )
    await client.start_listening()
    assert len(registered_handlers) == 1

    fake_chat = MagicMock()
    fake_chat.id = 111111
    fake_chat.username = ""
    fake_chat.title = "Source Loot"

    fake_event = MagicMock()
    fake_event.chat_id = -100111111
    fake_event.raw_text = "Deal https://www.amazon.in/dp/B0TEST"
    fake_event.photo = None
    fake_event.media = None
    fake_event.get_chat = AsyncMock(return_value=fake_chat)

    await registered_handlers[0](fake_event)
    await client.stop()

    assert len(received_payloads) == 1
    assert received_payloads[0].source_channel == "Source Loot"
    assert "https://www.amazon.in/dp/B0TEST" in received_payloads[0].raw_text
