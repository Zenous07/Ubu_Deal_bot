from pathlib import Path
from typing import Optional, Dict, Any, Union
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.database import (
    get_recent_deals,
    get_deal_stats,
    get_config_value,
    set_config_value,
    get_all_config,
    get_affiliate_tags,
    add_affiliate_tag,
    toggle_affiliate_tag,
    delete_affiliate_tag,
    get_channels,
    add_channel,
    toggle_channel,
    delete_channel,
    get_recent_logs,
)

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

# Pydantic Schemas for API Requests
class TagCreateRequest(BaseModel):
    platform_name: str
    domain: str
    param_name: str
    tag_value: str
    enabled: bool = True

class TagToggleRequest(BaseModel):
    enabled: bool

class ChannelCreateRequest(BaseModel):
    messaging_platform: str
    channel_id: str
    label: str
    direction: str
    enabled: bool = True

class ChannelToggleRequest(BaseModel):
    enabled: bool

class SettingsUpdateRequest(BaseModel):
    min_gap_seconds: Optional[int] = None
    freshness_window_minutes: Optional[int] = None
    duplicate_window_hours: Optional[int] = None

# Helper to get current DB path from app state
def _get_db(request: Request) -> Optional[Path]:
    return getattr(request.app.state, "db_path", None)

def _is_paused(db_path) -> bool:
    val = get_config_value("bot_paused", db_path=db_path, default="false")
    return str(val).strip().lower() in ("1", "true", "yes")

# UI Pages
@router.get("/", response_class=HTMLResponse)
async def page_index(request: Request):
    db_path = _get_db(request)
    deals = get_recent_deals(limit=100, db_path=db_path)
    stats = get_deal_stats(db_path=db_path)
    bot_paused = _is_paused(db_path)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "deals": deals,
            "stats": stats,
            "bot_paused": bot_paused,
            "active_tab": "feed",
        },
    )

@router.get("/tags", response_class=HTMLResponse)
async def page_tags(request: Request):
    db_path = _get_db(request)
    tags = get_affiliate_tags(db_path=db_path)
    bot_paused = _is_paused(db_path)
    return templates.TemplateResponse(
        request=request,
        name="tags.html",
        context={
            "tags": tags,
            "bot_paused": bot_paused,
            "active_tab": "tags",
        },
    )

@router.get("/channels", response_class=HTMLResponse)
async def page_channels(request: Request):
    db_path = _get_db(request)
    channels = get_channels(db_path=db_path)
    bot_paused = _is_paused(db_path)
    return templates.TemplateResponse(
        request=request,
        name="channels.html",
        context={
            "channels": channels,
            "bot_paused": bot_paused,
            "active_tab": "channels",
        },
    )

@router.get("/settings", response_class=HTMLResponse)
async def page_settings(request: Request):
    db_path = _get_db(request)
    cfg = get_all_config(db_path=db_path)
    bot_paused = _is_paused(db_path)
    return templates.TemplateResponse(
        request=request,
        name="settings.html",
        context={
            "config": cfg,
            "bot_paused": bot_paused,
            "active_tab": "settings",
        },
    )

@router.get("/logs", response_class=HTMLResponse)
async def page_logs(request: Request):
    db_path = _get_db(request)
    logs = get_recent_logs(limit=50, db_path=db_path)
    bot_paused = _is_paused(db_path)
    return templates.TemplateResponse(
        request=request,
        name="logs.html",
        context={
            "logs": logs,
            "bot_paused": bot_paused,
            "active_tab": "logs",
        },
    )

# REST APIs
@router.get("/api/deals")
async def api_get_deals(request: Request):
    db_path = _get_db(request)
    deals = get_recent_deals(limit=100, db_path=db_path)
    stats = get_deal_stats(db_path=db_path)
    return {
        "deals": [d.model_dump() for d in deals],
        "stats": stats,
        "bot_paused": _is_paused(db_path),
    }

@router.post("/api/pause")
async def api_pause_bot(request: Request):
    db_path = _get_db(request)
    set_config_value("bot_paused", "true", db_path=db_path)
    return {"bot_paused": True, "status": "Bot paused"}

@router.post("/api/resume")
async def api_resume_bot(request: Request):
    db_path = _get_db(request)
    set_config_value("bot_paused", "false", db_path=db_path)
    return {"bot_paused": False, "status": "Bot resumed"}

@router.get("/api/tags")
async def api_list_tags(request: Request):
    db_path = _get_db(request)
    tags = get_affiliate_tags(db_path=db_path)
    return [t.model_dump() for t in tags]

@router.post("/api/tags")
async def api_add_tag(req: TagCreateRequest, request: Request):
    db_path = _get_db(request)
    tag_id = add_affiliate_tag(
        platform_name=req.platform_name,
        domain=req.domain,
        param_name=req.param_name,
        tag_value=req.tag_value,
        enabled=req.enabled,
        db_path=db_path,
    )
    return {"id": tag_id, "status": "created"}

@router.post("/api/tags/{tag_id}/toggle")
async def api_toggle_tag(tag_id: int, req: TagToggleRequest, request: Request):
    db_path = _get_db(request)
    toggle_affiliate_tag(tag_id=tag_id, enabled=req.enabled, db_path=db_path)
    return {"id": tag_id, "enabled": req.enabled}

@router.post("/api/tags/{tag_id}/delete")
async def api_delete_tag(tag_id: int, request: Request):
    db_path = _get_db(request)
    delete_affiliate_tag(tag_id=tag_id, db_path=db_path)
    return {"id": tag_id, "status": "deleted"}

@router.get("/api/channels")
async def api_list_channels(request: Request):
    db_path = _get_db(request)
    channels = get_channels(db_path=db_path)
    return [c.model_dump() for c in channels]

@router.post("/api/channels")
async def api_add_channel(req: ChannelCreateRequest, request: Request):
    db_path = _get_db(request)
    channel_id = add_channel(
        messaging_platform=req.messaging_platform,
        channel_id=req.channel_id,
        label=req.label,
        direction=req.direction,
        enabled=req.enabled,
        db_path=db_path,
    )
    return {"id": channel_id, "status": "created"}

@router.post("/api/channels/{channel_id}/toggle")
async def api_toggle_channel(channel_id: Union[int, str], req: ChannelToggleRequest, request: Request):
    db_path = _get_db(request)
    toggle_channel(channel_pk_or_id=channel_id, enabled=req.enabled, db_path=db_path)
    return {"channel_id": channel_id, "enabled": req.enabled}

@router.post("/api/channels/{channel_id}/delete")
async def api_delete_channel(channel_id: Union[int, str], request: Request):
    db_path = _get_db(request)
    delete_channel(channel_pk_or_id=channel_id, db_path=db_path)
    return {"channel_id": channel_id, "status": "deleted"}

@router.get("/api/settings")
async def api_get_settings(request: Request):
    db_path = _get_db(request)
    return get_all_config(db_path=db_path)

@router.post("/api/settings")
async def api_update_settings(req: SettingsUpdateRequest, request: Request):
    db_path = _get_db(request)
    if req.min_gap_seconds is not None:
        set_config_value("min_gap_seconds", str(req.min_gap_seconds), db_path=db_path)
    if req.freshness_window_minutes is not None:
        set_config_value("freshness_window_minutes", str(req.freshness_window_minutes), db_path=db_path)
    if req.duplicate_window_hours is not None:
        set_config_value("duplicate_window_hours", str(req.duplicate_window_hours), db_path=db_path)
    return get_all_config(db_path=db_path)

@router.get("/api/logs")
async def api_get_logs(request: Request):
    db_path = _get_db(request)
    return get_recent_logs(limit=50, db_path=db_path)
