from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from typing import Dict, List, Optional
from app.models import AffiliateTagRecord

TRACKING_PARAM_PREFIXES = (
    "utm_",
    "af_",
    "pf_rd_",
    "pd_rd_",
    "affextparam",
    "otracker",
)

TRACKING_PARAMS = {
    # Attribution / deep-link / ad / analytics
    "atgsessionid",
    "ef_id",
    "deep_link_value",
    "is_retargeting",
    "fbclid",
    "gclid",
    "gbraid",
    "wbraid",
    "dclid",
    "msclkid",
    "yclid",
    "twclid",
    "ttclid",
    "li_fat_id",
    "mc_cid",
    "mc_eid",
    "igshid",
    "s_kwcid",
    "gad_source",
    "srsltid",
    "_ga",
    "_gl",
    "_hsenc",
    "_hsmi",
    "vero_id",
    "mkt_tok",
    "oly_enc_id",
    "oly_anon_id",
    "rb_clickid",
    # Amazon tracking / search / referral
    "tag",
    "linkcode",
    "linkid",
    "ascsubtag",
    "ref_",
    "crid",
    "sprefix",
    "dib",
    "dib_tag",
    "qid",
    "sr",
    "lv",
    "btn_type",
    "btn_ref",
    "channelid",
    "plpredirect",
    "hvadid",
    "hvpos",
    "hvnetw",
    "hvrand",
    "hvpone",
    "hvptwo",
    "hvqmt",
    "hvdev",
    "hvdvcmdl",
    "hvlocint",
    "hvlocphy",
    "hvtargid",
    "hydadcr",
    "mcid",
    "content-id",
    "camp",
    "creative",
    "creativeasin",
    "ie",
    # Flipkart tracking
    "affid",
    "cmpid",
    "ssid",
    "qh",
    "fm",
    "iid",
    "ppt",
    "ppn",
}

APPSFLYER_CONTEXT_PARAMS = {"pid", "c"}


def _clean_query_params(query_params: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """Return a copy of query_params with tracking/attribution parameters removed."""
    has_appsflyer_context = any(
        k.lower().startswith("af_")
        or k.lower() in {"deep_link_value", "is_retargeting", "atgsessionid"}
        for k in query_params
    )

    cleaned: Dict[str, List[str]] = {}
    for key, values in query_params.items():
        lower_key = key.lower()
        if lower_key.startswith(TRACKING_PARAM_PREFIXES) or lower_key in TRACKING_PARAMS:
            continue
        if has_appsflyer_context and lower_key in APPSFLYER_CONTEXT_PARAMS:
            continue
        cleaned[key] = values
    return cleaned


def strip_tracking_params(url: str) -> str:
    """Remove tracking, attribution, and deeplink query parameters while keeping functional ones."""
    if not url:
        return url
    try:
        parsed = urlparse(url)
        query_params = parse_qs(parsed.query, keep_blank_values=True)
        cleaned_params = _clean_query_params(query_params)
        new_query = urlencode(cleaned_params, doseq=True)
        return urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        ))
    except Exception:
        return url


def replace_affiliate_tag(url: str, tag_record: Optional[AffiliateTagRecord]) -> str:
    """
    Strip third-party tracking parameters and set the configured affiliate parameter
    using urllib.parse.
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
        query_params = _clean_query_params(parse_qs(parsed.query, keep_blank_values=True))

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
