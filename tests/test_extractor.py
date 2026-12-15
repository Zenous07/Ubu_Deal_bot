import pytest
import httpx
from app.pipeline.extractor import extract_urls, expand_url, expand_urls, extract_and_expand_first_url, is_potential_shortener

def test_extract_urls_single_and_multiple():
    text1 = "Check this deal: https://amzn.to/3xyz123 on Amazon!"
    assert extract_urls(text1) == ["https://amzn.to/3xyz123"]

    text2 = "Multiple links: http://fkrt.ly/abc and https://www.flipkart.com/item"
    assert extract_urls(text2) == ["http://fkrt.ly/abc", "https://www.flipkart.com/item"]

    text3 = "No links in this deal text ₹499 only"
    assert extract_urls(text3) == []

def test_extract_urls_strips_trailing_markdown_and_punctuation():
    text = "Deal *https://amzn.to/3VVFVRs* and _https://amzn.to/3VVbwml_ and [https://amzn.to/4g8UcB5]."
    assert extract_urls(text) == [
        "https://amzn.to/3VVFVRs",
        "https://amzn.to/3VVbwml",
        "https://amzn.to/4g8UcB5",
    ]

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

@pytest.mark.asyncio
async def test_expand_url_403_falls_back_to_get(monkeypatch):
    async def mock_head(client, url, *args, **kwargs):
        return httpx.Response(403, request=httpx.Request("HEAD", url))

    class MockStreamResponse:
        def __init__(self, url):
            self.is_redirect = False
            self.headers = {}
            self.url = httpx.URL("https://www.amazon.in/dp/B09NIKE?tag=old-21")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    def mock_stream(client, method, url, *args, **kwargs):
        return MockStreamResponse(url)

    monkeypatch.setattr(httpx.AsyncClient, "head", mock_head)
    monkeypatch.setattr(httpx.AsyncClient, "stream", mock_stream)

    resolved = await expand_url("https://amzn.to/3VVFVRs")
    assert resolved == "https://www.amazon.in/dp/B09NIKE?tag=old-21"


@pytest.mark.asyncio
async def test_expand_url_404_on_head_falls_back_to_get_for_link_amazon(monkeypatch):
    assert is_potential_shortener("https://link.amazon/B0e0x68ma") is True

    async def mock_head(client, url, *args, **kwargs):
        return httpx.Response(404, request=httpx.Request("HEAD", url))

    class MockStreamResponse:
        def __init__(self, url):
            self.is_redirect = False
            self.headers = {}
            self.url = httpx.URL("https://www.amazon.in/dp/B0HGGMT747?tag=old-21&linkCode=ml1")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    def mock_stream(client, method, url, *args, **kwargs):
        return MockStreamResponse(url)

    monkeypatch.setattr(httpx.AsyncClient, "head", mock_head)
    monkeypatch.setattr(httpx.AsyncClient, "stream", mock_stream)

    resolved = await expand_url("https://link.amazon/B0e0x68ma")
    assert resolved == "https://www.amazon.in/dp/B0HGGMT747?tag=old-21&linkCode=ml1"
