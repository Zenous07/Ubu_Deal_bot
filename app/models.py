from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from app.time_utils import now_ist

class DealRecord(BaseModel):
    id: Optional[int] = None
    source_channel: str
    platform: Optional[str] = None
    product_name: Optional[str] = None
    price: Optional[str] = None
    original_price: Optional[str] = None
    original_url: Optional[str] = None
    affiliate_url: Optional[str] = None
    has_photo: bool = False
    status: str = "pending"  # posted, duplicate, stale, failed, unsupported_platform
    created_at: Optional[datetime] = None
    posted_at: Optional[datetime] = None

class ChannelRecord(BaseModel):
    id: Optional[int] = None
    messaging_platform: str  # telegram or whatsapp
    channel_id: str
    label: str
    direction: str  # source or destination
    enabled: bool = True

class AffiliateTagRecord(BaseModel):
    id: Optional[int] = None
    platform_name: str
    domain: str
    param_name: str
    tag_value: str
    enabled: bool = True

class DealPayload(BaseModel):
    """Payload passing through the DealBot pipeline."""
    source_channel: str
    raw_text: str
    original_url: Optional[str] = None
    expanded_url: Optional[str] = None
    platform: Optional[str] = None
    affiliate_url: Optional[str] = None
    affiliate_urls: List[str] = Field(default_factory=list)
    url_replacements: Dict[str, str] = Field(default_factory=dict)
    unsupported_urls: List[str] = Field(default_factory=list)
    product_name: Optional[str] = None
    price: Optional[str] = None
    original_price: Optional[str] = None
    has_photo: bool = False
    photo_path: Optional[str] = None
    photo_bytes: Optional[bytes] = None
    created_at: datetime = Field(default_factory=now_ist)
    status: str = "pending"
    error_message: Optional[str] = None
