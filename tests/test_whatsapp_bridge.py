import json
import pytest
from pathlib import Path
from app.models import DealPayload
from app.whatsapp.bridge import WhatsAppBridge

@pytest.mark.asyncio
async def test_whatsapp_bridge_processes_json_line():
    received_payloads = []

    async def mock_handler(payload: DealPayload):
        received_payloads.append(payload)

    bridge = WhatsAppBridge(deal_handler=mock_handler)

    sample_json = json.dumps({
        "platform": "whatsapp",
        "source": "12036302482938@g.us",
        "source_name": "Loot Deals WA",
        "text": "boAt Earbuds ₹799 https://amzn.to/boat123",
        "has_media": False,
    })

    await bridge.handle_stdout_line(sample_json)

    assert len(received_payloads) == 1
    assert received_payloads[0].source_channel == "Loot Deals WA"
    assert "boAt Earbuds" in received_payloads[0].raw_text
    assert received_payloads[0].has_photo is False

@pytest.mark.asyncio
async def test_whatsapp_bridge_ignores_invalid_json():
    received_payloads = []

    async def mock_handler(payload: DealPayload):
        received_payloads.append(payload)

    bridge = WhatsAppBridge(deal_handler=mock_handler)
    # Status messages like QR code logs from Node.js
    await bridge.handle_stdout_line("QR code generated, scan with your phone")
    await bridge.handle_stdout_line("{invalid json")

    assert len(received_payloads) == 0

@pytest.mark.asyncio
async def test_whatsapp_bridge_handles_media_payload(tmp_path):
    received_payloads = []

    async def mock_handler(payload: DealPayload):
        received_payloads.append(payload)

    bridge = WhatsAppBridge(deal_handler=mock_handler, media_dir=tmp_path)

    sample_json = json.dumps({
        "platform": "whatsapp",
        "source": "12036302482938@g.us",
        "source_name": "WA Loot",
        "text": "Shirt at ₹299 https://fkrt.ly/shirt",
        "has_media": True,
        "media_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        "mimetype": "image/png",
    })

    await bridge.handle_stdout_line(sample_json)

    assert len(received_payloads) == 1
    assert received_payloads[0].has_photo is True
    assert received_payloads[0].photo_path is not None
    assert Path(received_payloads[0].photo_path).exists()
