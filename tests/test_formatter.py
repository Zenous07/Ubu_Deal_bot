import pytest
from app.pipeline.formatter import format_deal_message, format_multi_deal_message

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

def test_format_multi_deal_message_preserves_sections_and_labels():
    raw = """GRAB : Upto 50% Off On Nike Shoes.

Men : https://amzn.to/3VVFVRs
Women : https://amzn.to/3VVbwml

Upto 50% Off On Nike Bags & Backpacks.

https://amzn.to/4g8UcB5
Join: https://t.me/spamchannel"""

    replacements = {
        "https://amzn.to/3VVFVRs": "https://www.amazon.in/dp/B01MEN?tag=yourtag-21",
        "https://amzn.to/3VVbwml": "https://www.amazon.in/dp/B02WOMEN?tag=yourtag-21",
        "https://amzn.to/4g8UcB5": "https://www.amazon.in/dp/B03BAGS?tag=yourtag-21",
    }
    formatted = format_multi_deal_message(
        raw_text=raw,
        url_replacements=replacements,
        unsupported_urls=["https://t.me/spamchannel"],
    )

    assert "GRAB : Upto 50% Off On Nike Shoes." in formatted
    assert "Men : https://www.amazon.in/dp/B01MEN?tag=yourtag-21" in formatted
    assert "Women : https://www.amazon.in/dp/B02WOMEN?tag=yourtag-21" in formatted
    assert "Upto 50% Off On Nike Bags & Backpacks." in formatted
    assert "🛒 Buy now → https://www.amazon.in/dp/B03BAGS?tag=yourtag-21" in formatted
    assert "t.me/spamchannel" not in formatted
    assert "Join:" not in formatted
