from pcquote.crawler.parser import parse_price, parse_product_list
from tests.conftest import FIXTURES


def _html() -> str:
    return (FIXTURES / "danawa" / "cpu_list_synthetic.html").read_text(encoding="utf-8")


def test_parses_products_and_skips_ads_and_soldout():
    products = parse_product_list(_html())
    assert [p.code for p in products] == ["100001", "100002"]


def test_fields():
    first = parse_product_list(_html())[0]
    assert first.name.startswith("AMD 라이젠7-6세대 9800X3D")
    assert first.price == 689_000
    assert first.rank == 1
    assert first.url == "https://prod.danawa.com/info/?pcode=100001"
    assert first.image_url == "https://img.danawa.com/prod_img/100001.jpg"  # lazy-load 원본 우선
    assert "소켓AM5" in first.spec_text


def test_rank_offset_for_later_pages():
    products = parse_product_list(_html(), rank_offset=30)
    assert [p.rank for p in products] == [31, 32]


def test_parse_price():
    assert parse_price("1,234,000원") == 1_234_000
    assert parse_price("일시품절") is None


def test_empty_page():
    assert parse_product_list("<html><body>Access Denied</body></html>") == []
