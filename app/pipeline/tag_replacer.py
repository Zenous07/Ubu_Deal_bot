from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from typing import Optional
from app.models import AffiliateTagRecord

def replace_affiliate_tag(url: str, tag_record: Optional[AffiliateTagRecord]) -> str:
    """
    Replace existing affiliate parameter with configured tag value using urllib.parse.
    If platform is disabled or tag value is empty, returns original URL as-is.
    """
    if not url or not tag_record:
        return url

    # If platform disabled or tag value empty, post as-is
    if not tag_record.enabled or not tag_record.tag_value or not tag_record.tag_value.strip():
        return url

    try:
        parsed = urlparse(url)
        # Parse query parameters (keep_blank_values=True)
        query_params = parse_qs(parsed.query, keep_blank_values=True)

        # Support single param or comma-separated params (e.g. "utm_source, utm_medium")
        params_to_replace = [p.strip() for p in tag_record.param_name.split(",") if p.strip()]

        for param in params_to_replace:
            # Overwrite or insert our tag value
            query_params[param] = [tag_record.tag_value.strip()]

        # Re-encode query string (doseq=True flattens lists)
        new_query = urlencode(query_params, doseq=True)

        new_url = urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        ))
        return new_url
    except Exception:
        return url
