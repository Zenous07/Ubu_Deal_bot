import pytest
from app.models import AffiliateTagRecord
from app.pipeline.tag_replacer import replace_affiliate_tag, strip_tracking_params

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


def test_replace_affiliate_tag_strips_myntra_wishlink_appsflyer_tracking():
    tag_record = AffiliateTagRecord(
        id=4,
        platform_name="Myntra",
        domain="myntra.com",
        param_name="ef_id",
        tag_value="your_ef_id",
        enabled=True,
    )
    long_url = (
        "https://www.myntra.com/myntra?sort=discount"
        "&f=Brand%3AADIDAS+Originals%3A%3ACoupons%3ATIME2SAVE_132597"
        "&atgSessionId=S2oBdmzgkyyP6sGUVo8Cjr_p71586732"
        "&af_click_lookback=1d&af_force_deeplink=true&af_siteid=Wishlink"
        "&c=S2oBdmzgkyyP6sGUVo8Cjr_p71586732"
        "&deep_link_value=myntra%3A%2F%2Fmyntra.com%2Fmyntra%3Fsort%3Ddiscount%26f%3DBrand%253AADIDAS%2BOriginals%253A%253ACoupons%253ATIME2SAVE_132597"
        "&pid=wishlink_int&af_pmod_priority=equal&is_retargeting=true"
        "&af_xp=custom&af_ref=Wishlink_S2oBdmzgkyyP6sGUVo8Cjr_p71586732"
        "&af_dp=myntra%3A%2F%2Fmyntra.com%2Fmyntra%3Fsort%3Ddiscount%26f%3DBrand%253AADIDAS%2BOriginals%253A%253ACoupons%253ATIME2SAVE_132597"
        "&ef_id=old_ef_id"
    )
    replaced = replace_affiliate_tag(long_url, tag_record)
    assert replaced == (
        "https://www.myntra.com/myntra?sort=discount"
        "&f=Brand%3AADIDAS+Originals%3A%3ACoupons%3ATIME2SAVE_132597"
        "&ef_id=your_ef_id"
    )


def test_replace_affiliate_tag_strips_amazon_tracking_keeps_functional_params():
    tag_record = AffiliateTagRecord(
        id=1,
        platform_name="Amazon India",
        domain="amazon.in",
        param_name="tag",
        tag_value="mytag-21",
        enabled=True,
    )
    long_url = (
        "https://www.amazon.in/dp/B0HGGMT747?th=1&lv=shuf&linkCode=ml1"
        "&ascsubtag=srctok-64ece76d4e7e4e48&btn_type=ss"
        "&linkId=99f1a9c32a5a686c85068a927b764640&tag=prasad6-21"
        "&btn_ref=srctok-64ece76d4e7e4e48&channelId=704"
        "&ref_=cm_sw_r_as_gl_apa_gl_i_N030TA0K26DZQPQMZ1KT&plpRedirect=mhFallback"
    )
    replaced = replace_affiliate_tag(long_url, tag_record)
    assert replaced == "https://www.amazon.in/dp/B0HGGMT747?th=1&tag=mytag-21"


def test_strip_tracking_params_preserves_flipkart_pid():
    url = "https://www.flipkart.com/item?pid=MOB123&affid=old&otracker=search&utm_source=tg"
    assert strip_tracking_params(url) == "https://www.flipkart.com/item?pid=MOB123"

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


def test_replace_affiliate_tag_strips_myntra_wishlink_appsflyer_tracking():
    tag_record = AffiliateTagRecord(
        id=4,
        platform_name="Myntra",
        domain="myntra.com",
        param_name="ef_id",
        tag_value="your_ef_id",
        enabled=True,
    )
    long_url = (
        "https://www.myntra.com/myntra?sort=discount"
        "&f=Brand%3AADIDAS+Originals%3A%3ACoupons%3ATIME2SAVE_132597"
        "&atgSessionId=S2oBdmzgkyyP6sGUVo8Cjr_p71586732"
        "&af_click_lookback=1d&af_force_deeplink=true&af_siteid=Wishlink"
        "&c=S2oBdmzgkyyP6sGUVo8Cjr_p71586732"
        "&deep_link_value=myntra%3A%2F%2Fmyntra.com%2Fmyntra%3Fsort%3Ddiscount%26f%3DBrand%253AADIDAS%2BOriginals%253A%253ACoupons%253ATIME2SAVE_132597"
        "&pid=wishlink_int&af_pmod_priority=equal&is_retargeting=true"
        "&af_xp=custom&af_ref=Wishlink_S2oBdmzgkyyP6sGUVo8Cjr_p71586732"
        "&af_dp=myntra%3A%2F%2Fmyntra.com%2Fmyntra%3Fsort%3Ddiscount%26f%3DBrand%253AADIDAS%2BOriginals%253A%253ACoupons%253ATIME2SAVE_132597"
        "&ef_id=old_ef_id"
    )
    replaced = replace_affiliate_tag(long_url, tag_record)
    assert replaced == (
        "https://www.myntra.com/myntra?sort=discount"
        "&f=Brand%3AADIDAS+Originals%3A%3ACoupons%3ATIME2SAVE_132597"
        "&ef_id=your_ef_id"
    )


def test_replace_affiliate_tag_strips_amazon_tracking_keeps_functional_params():
    tag_record = AffiliateTagRecord(
        id=1,
        platform_name="Amazon India",
        domain="amazon.in",
        param_name="tag",
        tag_value="mytag-21",
        enabled=True,
    )
    long_url = (
        "https://www.amazon.in/dp/B0HGGMT747?th=1&lv=shuf&linkCode=ml1"
        "&ascsubtag=srctok-64ece76d4e7e4e48&btn_type=ss"
        "&linkId=99f1a9c32a5a686c85068a927b764640&tag=prasad6-21"
        "&btn_ref=srctok-64ece76d4e7e4e48&channelId=704"
        "&ref_=cm_sw_r_as_gl_apa_gl_i_N030TA0K26DZQPQMZ1KT&plpRedirect=mhFallback"
    )
    replaced = replace_affiliate_tag(long_url, tag_record)
    assert replaced == "https://www.amazon.in/dp/B0HGGMT747?th=1&tag=mytag-21"


def test_strip_tracking_params_preserves_flipkart_pid():
    url = "https://www.flipkart.com/item?pid=MOB123&affid=old&otracker=search&utm_source=tg"
    assert strip_tracking_params(url) == "https://www.flipkart.com/item?pid=MOB123"
