import pytest
from app.pipeline.formatter import format_deal_message

def test_format_deal_message_with_mrp():
    formatted = format_deal_message(
        product_name="boAt Rockerz 255 Pro+",
        price="₹999",
        original_price="₹1,999",
        affiliate_url="https://amzn.to/yourafflink",
    )
    expected = (
        "boAt Rockerz 255 Pro+\n"
        "₹999  ~~₹1,999~~\n"
        "🛒 Buy now → https://amzn.to/yourafflink"
    )
    assert formatted == expected

def test_format_deal_message_without_mrp():
    formatted = format_deal_message(
        product_name="boAt Rockerz 255 Pro+",
        price="₹999",
        original_price=None,
        affiliate_url="https://amzn.to/yourafflink",
    )
    expected = (
        "boAt Rockerz 255 Pro+\n"
        "₹999\n"
        "🛒 Buy now → https://amzn.to/yourafflink"
    )
    assert formatted == expected

def test_format_deal_message_minimal_fallback():
    formatted = format_deal_message(
        product_name=None,
        price=None,
        original_price=None,
        affiliate_url="https://amzn.to/yourafflink",
    )
    assert "🛒 Buy now → https://amzn.to/yourafflink" in formatted
