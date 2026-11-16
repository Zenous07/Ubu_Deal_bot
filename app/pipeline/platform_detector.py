from urllib.parse import urlparse
from typing import Optional, Union
from pathlib import Path
from app.database import get_affiliate_tags
from app.models import AffiliateTagRecord

def extract_domain(url: str) -> Optional[str]:
    """Extract clean base domain from a URL, stripping scheme, port, and www."""
    if not url:
        return None
    try:
        parsed = urlparse(url)
        netloc = parsed.netloc.split(":")[0].strip().lower()
        if not netloc:
            return None
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc
    except Exception:
        return None

def detect_platform(url: str, db_path: Optional[Union[str, Path]] = None, test_db: Optional[Union[str, Path]] = None) -> Optional[AffiliateTagRecord]:
    """
    Match URL domain against configured affiliate_tags in SQLite.
    Returns the matching AffiliateTagRecord or None if unsupported.
    """
    domain = extract_domain(url)
    if not domain:
        return None

    configured_tags = get_affiliate_tags(db_path=db_path, test_db=test_db)

    # 1. Exact match on domain
    for tag in configured_tags:
        clean_tag_domain = tag.domain.lower()
        if clean_tag_domain.startswith("www."):
            clean_tag_domain = clean_tag_domain[4:]
        if domain == clean_tag_domain:
            return tag

    # 2. Subdomain match (e.g. dl.flipkart.com matches flipkart.com)
    for tag in configured_tags:
        clean_tag_domain = tag.domain.lower()
        if clean_tag_domain.startswith("www."):
            clean_tag_domain = clean_tag_domain[4:]
        if domain.endswith("." + clean_tag_domain):
            return tag

    return None
