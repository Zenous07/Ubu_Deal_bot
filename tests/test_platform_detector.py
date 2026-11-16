import pytest
from app.database import init_db, add_affiliate_tag
from app.pipeline.platform_detector import detect_platform, extract_domain

@pytest.fixture
def populated_db(tmp_path):
    db_file = tmp_path / "test_detector.db"
    init_db(db_file)
    return db_file

def test_extract_domain():
    assert extract_domain("https://www.amazon.in/dp/B08XYZ") == "amazon.in"
    assert extract_domain("https://dl.flipkart.com/s/item123") == "dl.flipkart.com"
    assert extract_domain("http://meesho.com/p/123") == "meesho.com"
    assert extract_domain("not a url") is None

def test_detect_platform_preloaded(populated_db):
    tag = detect_platform("https://www.amazon.in/dp/B08XYZ", test_db=populated_db)
    assert tag is not None
    assert tag.platform_name == "Amazon India"
    assert tag.param_name == "tag"

    fk_tag = detect_platform("https://www.flipkart.com/product-p-123", test_db=populated_db)
    assert fk_tag is not None
    assert fk_tag.platform_name == "Flipkart"
    assert fk_tag.param_name == "affid"

def test_detect_platform_unsupported(populated_db):
    tag = detect_platform("https://www.randomshop123.com/item", test_db=populated_db)
    assert tag is None

def test_detect_platform_custom_added(populated_db):
    add_affiliate_tag("Nykaa", "nykaa.com", "utm_source", "my_nykaa_tag", test_db=populated_db)
    tag = detect_platform("https://www.nykaa.com/lipstick/p/456", test_db=populated_db)
    assert tag is not None
    assert tag.platform_name == "Nykaa"
    assert tag.tag_value == "my_nykaa_tag"
