import pytest
from fastapi.testclient import TestClient
from app.database import init_db
from app.web.server import create_app

@pytest.fixture
def client(tmp_path):
    db_file = tmp_path / "test_web.db"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)

def test_dashboard_index_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "DealBot" in response.text
    assert "Live Deal Feed" in response.text

def test_api_deals_json(client):
    response = client.get("/api/deals")
    assert response.status_code == 200
    data = response.json()
    assert "deals" in data
    assert "stats" in data
    assert "bot_paused" in data

def test_api_bot_pause_resume(client):
    # Pause
    res_pause = client.post("/api/pause")
    assert res_pause.status_code == 200
    assert res_pause.json()["bot_paused"] is True

    # Resume
    res_resume = client.post("/api/resume")
    assert res_resume.status_code == 200
    assert res_resume.json()["bot_paused"] is False

def test_affiliate_tags_web_and_api(client):
    # View HTML page
    res_page = client.get("/tags")
    assert res_page.status_code == 200
    assert "Affiliate Tag Manager" in res_page.text

    # Add tag
    payload = {
        "platform_name": "Tata Cliq",
        "domain": "tatacliq.com",
        "param_name": "utm_source",
        "tag_value": "dealbot_cliq",
    }
    res_add = client.post("/api/tags", json=payload)
    assert res_add.status_code == 200

    # Get list
    res_list = client.get("/api/tags")
    tags = res_list.json()
    new_tag = next((t for t in tags if t["domain"] == "tatacliq.com"), None)
    assert new_tag is not None

    # Toggle
    res_toggle = client.post(f"/api/tags/{new_tag['id']}/toggle", json={"enabled": False})
    assert res_toggle.status_code == 200

    # Delete
    res_del = client.post(f"/api/tags/{new_tag['id']}/delete")
    assert res_del.status_code == 200

def test_channels_web_and_api(client):
    res_page = client.get("/channels")
    assert res_page.status_code == 200

    # Add channel
    payload = {
        "messaging_platform": "telegram",
        "channel_id": "-100998877",
        "label": "Test Channel",
        "direction": "source",
    }
    res_add = client.post("/api/channels", json=payload)
    assert res_add.status_code == 200

    res_list = client.get("/api/channels")
    channels = res_list.json()
    added = next((c for c in channels if c["channel_id"] == "-100998877"), None)
    assert added is not None

    # Toggle
    res_toggle = client.post(f"/api/channels/{added['id']}/toggle", json={"enabled": False})
    assert res_toggle.status_code == 200

    # Delete
    res_del = client.post(f"/api/channels/{added['id']}/delete")
    assert res_del.status_code == 200

def test_settings_web_and_api(client):
    res_page = client.get("/settings")
    assert res_page.status_code == 200

    payload = {
        "min_gap_seconds": 45,
        "freshness_window_minutes": 15,
        "duplicate_window_hours": 48,
    }
    res_update = client.post("/api/settings", json=payload)
    assert res_update.status_code == 200
    cfg = res_update.json()
    assert cfg["min_gap_seconds"] == "45"
    assert cfg["freshness_window_minutes"] == "15"
    assert cfg["duplicate_window_hours"] == "48"

def test_logs_web_and_api(client):
    res_page = client.get("/logs")
    assert res_page.status_code == 200
    assert "System Logs" in res_page.text

    res_api = client.get("/api/logs")
    assert res_api.status_code == 200
    assert isinstance(res_api.json(), list)
