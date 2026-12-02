import pytest
from app.pipeline.parser import parse_product_details, extract_product_name, extract_prices

def test_extract_product_name():
    msg1 = """boAt Rockerz 255 Pro+
₹999  MRP ₹1,999
https://amzn.to/abc"""
    assert extract_product_name(msg1) == "boAt Rockerz 255 Pro+"

    msg2 = """https://amzn.to/abc
₹499
Noise ColorFit Pulse Grand Smart Watch"""
    assert extract_product_name(msg2) == "Noise ColorFit Pulse Grand Smart Watch"

def test_extract_prices():
    # Discounted and MRP with standard symbol
    msg1 = "boAt Rockerz 255 Pro+\n₹999  ~~₹1,999~~"
    disc1, orig1 = extract_prices(msg1)
    assert disc1 == "₹999"
    assert orig1 == "₹1,999"

    # MRP with keyword
    msg2 = "Item at ₹1,299 (MRP: 2499)"
    disc2, orig2 = extract_prices(msg2)
    assert disc2 == "₹1,299"
    assert orig2 == "₹2,499"

    # Single price only
    msg3 = "Only ₹499 for limited time!"
    disc3, orig3 = extract_prices(msg3)
    assert disc3 == "₹499"
    assert orig3 is None

    # Rs. notation normalized to ₹
    msg4 = "Flat Rs. 799 (Was Rs. 1599)"
    disc4, orig4 = extract_prices(msg4)
    assert disc4 == "₹799"
    assert orig4 == "₹1,599"

def test_parse_product_details_full():
    msg = """boAt Rockerz 255 Pro+
₹999  ~~₹1,999~~
🛒 Loot deal on Amazon!
https://amzn.to/3xyz"""
    details = parse_product_details(msg)
    assert details["product_name"] == "boAt Rockerz 255 Pro+"
    assert details["price"] == "₹999"
    assert details["original_price"] == "₹1,999"

def test_extract_product_name_skips_spaced_price_and_variant_url_lines():
    msg = """₹ 999
Rs. 1,499
M.R.P.: ₹2,999
Men : https://amzn.to/3VVFVRs
Nike Running Shoes"""
    assert extract_product_name(msg) == "Nike Running Shoes"

    inline_msg = "Nike Shoes https://amzn.to/3VVFVRs"
    assert extract_product_name(inline_msg) == "Nike Shoes"

def test_extract_prices_mrp_before_deal_price():
    msg = "M.R.P.: ₹1,999 | Deal Price ₹999"
    disc, orig = extract_prices(msg)
    assert disc == "₹999"
    assert orig == "₹1,999"


def test_extract_prices_reg_at_format():
    msg = """💥Solimo Container, 1900 ml, Set of 4
💰Deal @ Rs.258🔥. ❌Reg @ 399
🔗https://link.amazon/B0dspBPfE"""
    assert extract_product_name(msg) == "💥Solimo Container, 1900 ml, Set of 4"
    disc, orig = extract_prices(msg)
    assert disc == "₹258"
    assert orig == "₹399"
