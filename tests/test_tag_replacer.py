import pytest
from app.models import AffiliateTagRecord
from app.pipeline.tag_replacer import replace_affiliate_tag

def test_replace_affiliate_tag_amazon():
    tag_record = AffiliateTagRecord(
        id=1,
        platform_name="Amazon India",
        domain="amazon.in",
        param_name="tag",
        tag_value="mytag-21",
        enabled=True,
    )
    # Existing tag replaced
    url1 = "https://www.amazon.in/dp/B08XYZ?tag=someoneelses-21&ref=deals"
    replaced1 = replace_affiliate_tag(url1, tag_record)
    assert "tag=mytag-21" in replaced1
    assert "someoneelses-21" not in replaced1
    assert "ref=deals" in replaced1

    # No tag previously present
    url2 = "https://www.amazon.in/dp/B08XYZ"
    replaced2 = replace_affiliate_tag(url2, tag_record)
    assert replaced2 == "https://www.amazon.in/dp/B08XYZ?tag=mytag-21"

def test_replace_affiliate_tag_flipkart():
    tag_record = AffiliateTagRecord(
        id=2,
        platform_name="Flipkart",
        domain="flipkart.com",
        param_name="affid",
        tag_value="myflipaffid",
        enabled=True,
    )
    url = "https://www.flipkart.com/item?pid=123&affid=oldaffid"
    replaced = replace_affiliate_tag(url, tag_record)
    assert "affid=myflipaffid" in replaced
    assert "oldaffid" not in replaced
    assert "pid=123" in replaced

def test_replace_affiliate_tag_disabled_platform():
    tag_record = AffiliateTagRecord(
        id=1,
        platform_name="Amazon India",
        domain="amazon.in",
        param_name="tag",
        tag_value="mytag-21",
        enabled=False,
    )
    url = "https://www.amazon.in/dp/B08XYZ?tag=someoneelses-21"
    replaced = replace_affiliate_tag(url, tag_record)
    assert replaced == url

def test_replace_affiliate_tag_no_tag_value():
    tag_record = AffiliateTagRecord(
        id=1,
        platform_name="Amazon India",
        domain="amazon.in",
        param_name="tag",
        tag_value="",
        enabled=True,
    )
    url = "https://www.amazon.in/dp/B08XYZ?tag=someoneelses-21"
    replaced = replace_affiliate_tag(url, tag_record)
    assert replaced == url
