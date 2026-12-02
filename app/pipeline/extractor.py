import asyncio
import re
from typing import List, Optional
from urllib.parse import urljoin
import httpx

URL_REGEX = re.compile(
    r'(https?://[^\s<>"\')]+[^\s<>"\'.,;!?:)*_~\]])',
    re.IGNORECASE,
)

SHORTENER_DOMAINS = {
    "amzn.to",
    "fkrt.ly",
    "dl.flipkart.com",
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "cutt.ly",
    "shorturl.at",
    "rb.gy",
    "is.gd",
    "v.gd",
    "buff.ly",
    "ow.ly",
}

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

def extract_urls(text: str) -> List[str]:
    """Extract all HTTP/HTTPS URLs from the input text."""
    if not text:
        return []
    matches = URL_REGEX.findall(text)
    return [m.strip() for m in matches if m.strip()]

def is_potential_shortener(url: str) -> bool:
    """Check if the URL belongs to a known shortener or is a shortened link."""
    domain_match = re.search(r'https?://([^/:]+)', url, re.IGNORECASE)
    if not domain_match:
        return False
    domain = domain_match.group(1).lower()
    return any(domain == s or domain.endswith("." + s) for s in SHORTENER_DOMAINS)

def normalize_shorthand_url(url: str) -> str:
    """
    Normalize non-standard channel shorthand URLs (e.g. https://link.amazon/B0dspBPfE)
    into standard canonical URLs before expansion/platform detection.
    """
    if not url:
        return url
    match = re.match(r'^https?://(?:www\.)?link\.amazon/([A-Za-z0-9]{10})(?:[/?#].*)?$', url.strip(), re.IGNORECASE)
    if match:
        asin = match.group(1)
        return f"https://www.amazon.in/dp/{asin}"
    match_path = re.match(r'^https?://(?:www\.)?link\.amazon/(.+)$', url.strip(), re.IGNORECASE)
    if match_path:
        return f"https://www.amazon.in/{match_path.group(1).lstrip('/')}"
    return url

async def expand_url(url: str, timeout: float = 8.0, max_redirects: int = 5) -> str:
    """
    Follow redirect chains via HTTP HEAD requests to retrieve the canonical destination URL.
    Falls back gracefully to GET if HEAD is not allowed (HTTP 405), or returns original URL on failure.
    """
    if not url:
        return url

    normalized = normalize_shorthand_url(url)
    if normalized != url:
        return normalized

    headers = {"User-Agent": DEFAULT_USER_AGENT}
    current_url = url

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, max_redirects=max_redirects) as client:
            try:
                resp = await client.head(current_url, headers=headers)
                # If the client followed redirects to a 200 OK
                if resp.status_code == 200:
                    return str(resp.url)
                # If response has a location header (e.g. 3xx redirect not auto-followed or mocked)
                if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("Location") or resp.headers.get("location")
                    if loc:
                        return urljoin(str(resp.url), loc)
                if resp.status_code in (400, 403, 405):
                    # Fallback to GET for servers that reject or block HEAD
                    async with client.stream("GET", current_url, headers=headers) as get_resp:
                        if get_resp.is_redirect:
                            loc = get_resp.headers.get("Location") or get_resp.headers.get("location")
                            if loc:
                                return urljoin(str(get_resp.url), loc)
                        return str(get_resp.url)
                return str(resp.url)
            except httpx.HTTPStatusError:
                pass
            except Exception:
                pass
    except Exception:
        pass

    return current_url

async def expand_urls(urls: List[str], timeout: float = 8.0, max_redirects: int = 5) -> List[str]:
    """Expand multiple URLs concurrently while preserving order."""
    if not urls:
        return []
    return list(await asyncio.gather(*(expand_url(u, timeout=timeout, max_redirects=max_redirects) for u in urls)))

async def extract_and_expand_first_url(text: str) -> Optional[str]:
    """Extract the first URL from text and expand it if it's shortened."""
    urls = extract_urls(text)
    if not urls:
        return None
    first_url = urls[0]
    return await expand_url(first_url)
