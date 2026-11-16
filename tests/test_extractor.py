import pytest
import httpx
from app.pipeline.extractor import extract_urls, expand_url, extract_and_expand_first_url

def test_extract_urls_single_and_multiple():
    text1 = "Check this deal: https://amzn.to/3xyz123 on Amazon!"
    assert extract_urls(text1) == ["https://amzn.to/3xyz123"]

    text2 = "Multiple links: http://fkrt.ly/abc and https://www.flipkart.com/item"
    assert extract_urls(text2) == ["http://fkrt.ly/abc", "https://www.flipkart.com/item"]

    text3 = "No links in this deal text ₹499 only"
    assert extract_urls(text3) == []

@pytest.mark.asyncio
async def test_expand_url_follows_redirects(monkeypatch):
    # Mock httpx AsyncClient head response
    async def mock_head(client, url, *args, **kwargs):
        if "amzn.to/short123" in str(url):
            return httpx.Response(
                301,
                headers={"Location": "https://www.amazon.in/dp/B08XYZ?tag=old-21"},
                request=httpx.Request("HEAD", url),
            )
        return httpx.Response(200, request=httpx.Request("HEAD", url))

    monkeypatch.setattr(httpx.AsyncClient, "head", mock_head)

    resolved = await expand_url("https://amzn.to/short123")
    assert resolved == "https://www.amazon.in/dp/B08XYZ?tag=old-21"

@pytest.mark.asyncio
async def test_expand_url_unshortened_returns_original():
    url = "https://www.amazon.in/dp/B08XYZ?tag=test-21"
    resolved = await expand_url(url)
    assert resolved == url

@pytest.mark.asyncio
async def test_expand_url_handles_timeout_gracefully(monkeypatch):
    async def mock_timeout(client, url, *args, **kwargs):
        raise httpx.TimeoutException("Connection timed out")

    monkeypatch.setattr(httpx.AsyncClient, "head", mock_timeout)

    original = "https://amzn.to/timeout_link"
    resolved = await expand_url(original)
    assert resolved == original

@pytest.mark.asyncio
async def test_extract_and_expand_first_url(monkeypatch):
    async def mock_head(client, url, *args, **kwargs):
        return httpx.Response(
            302,
            headers={"Location": "https://www.flipkart.com/product-abc?affid=old"},
            request=httpx.Request("HEAD", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "head", mock_head)

    msg = "Huge drop! ₹1,299 only https://fkrt.ly/loot"
    url = await extract_and_expand_first_url(msg)
    assert url == "https://www.flipkart.com/product-abc?affid=old"
