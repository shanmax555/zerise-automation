from src.zerise.config import CATEGORY_QUOTAS, TOTAL_DAILY_QUOTA
from src.zerise.discovery import identify_platform, is_likely_product_url, normalize_url


def test_quotas_sum_to_50():
    assert CATEGORY_QUOTAS["Women's Fashion"] == 30
    assert CATEGORY_QUOTAS["Men's Fashion"] == 10
    assert CATEGORY_QUOTAS["Aesthetic Accessories & Lifestyle"] == 10
    assert TOTAL_DAILY_QUOTA == 50


def test_platform_rules_allow_and_exclude():
    assert identify_platform("https://www.myntra.com/kurtas/brand/product/1234567/buy") == "Myntra"
    assert identify_platform("https://www.meesho.com/short-kurti/p/abc123") == "Meesho"
    assert identify_platform("https://www.flipkart.com/item/p/itm123?pid=XYZ") == "Flipkart"
    assert identify_platform("https://www.ajio.com/item/p/461234567_black") == "Ajio"

    # Strictly exclude Amazon and other platforms
    assert identify_platform("https://www.amazon.in/dp/B012345678") is None
    assert identify_platform("https://amzn.in/d/12345") is None
    assert identify_platform("https://www.nykaa.com/product/p/123") is None
    assert identify_platform("https://www.pinterest.com/pin/123") is None


def test_normalize_url_strips_tracking():
    u1 = "https://www.myntra.com/tops/brand/1234567/buy/?utm_source=ddg&affid=99"
    assert normalize_url(u1) == "https://www.myntra.com/tops/brand/1234567/buy"

    u2 = "https://www.flipkart.com/watch/p/itm123?pid=WCH123&lid=LST123&cmpid=1"
    assert normalize_url(u2) == "https://www.flipkart.com/watch/p/itm123?pid=WCH123"


def test_product_url_detection():
    assert is_likely_product_url("https://www.myntra.com/tops/brand/1234567/buy", "Myntra")
    assert not is_likely_product_url("https://www.myntra.com/login", "Myntra")
    assert is_likely_product_url("https://www.meesho.com/kurti/p/abc12", "Meesho")
    assert is_likely_product_url("https://www.ajio.com/bag/p/460123456_tan", "Ajio")
