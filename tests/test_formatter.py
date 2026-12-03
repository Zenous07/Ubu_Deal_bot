import pytest
from app.pipeline.formatter import (
    format_deal_message,
    format_multi_deal_message,
    trim_caption,
    _tg_len,
)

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


def test_trim_caption_keeps_short_text_unchanged():
    text = "Short Product\n₹499\n🛒 Buy now → https://amzn.to/short"
    assert trim_caption(text) == text


def test_trim_caption_preserves_link_on_long_single_deal():
    long_title = "A" * 1200
    link = "https://www.amazon.in/dp/B012345678?tag=mytag-21"
    text = f"{long_title}\n₹999  ~~₹1,999~~\n🛒 Buy now → {link}"

    trimmed = trim_caption(text)
    assert _tg_len(trimmed) <= 1024
    assert link in trimmed
    assert trimmed.endswith(f"🛒 Buy now → {link}")


def test_trim_caption_preserves_all_links_in_multi_deal():
    link1 = "https://www.amazon.in/dp/B01MEN?tag=mytag-21"
    link2 = "https://www.amazon.in/dp/B02WOMEN?tag=mytag-21"
    promo = "\n".join([f"Feature line {i}: " + ("X" * 100) for i in range(15)])
    text = f"Mega Sale!\n{promo}\nMen : {link1}\nWomen : {link2}"

    trimmed = trim_caption(text)
    assert _tg_len(trimmed) <= 1024
    assert link1 in trimmed
    assert link2 in trimmed


def test_trim_caption_compacts_single_oversized_line_with_url():
    link = "https://www.amazon.in/dp/B099999999?tag=mytag-21"
    text = ("Deal description " * 80) + link

    trimmed = trim_caption(text)
    assert _tg_len(trimmed) <= 1024
    assert link in trimmed


def test_trim_caption_handles_emojis_utf16_length():
    link = "https://amzn.to/emoji"
    text = ("🔥" * 600) + f"\n🛒 Buy now → {link}"

    trimmed = trim_caption(text)
    assert _tg_len(trimmed) <= 1024
    assert link in trimmed
