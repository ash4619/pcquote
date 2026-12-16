"""다나와 상품 목록 HTML → RawProduct. 네트워크를 쓰지 않는 순수 함수만 둔다.

셀렉터는 다나와 목록 페이지(prod.danawa.com/list/?cate=...) 구조 기준이다.
다나와가 마크업을 바꾸면 이 파일만 고치면 된다.
"""

import re
from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser, LexborNode

_ITEM_ID = re.compile(r"^productItem(\d+)$")
_DIGITS = re.compile(r"[^\d]")


@dataclass(frozen=True)
class RawProduct:
    code: str
    name: str
    price: int
    rank: int
    url: str
    image_url: str
    spec_text: str


def parse_price(text: str) -> int | None:
    digits = _DIGITS.sub("", text)
    return int(digits) if digits else None


def _text(node: LexborNode | None) -> str:
    return node.text(strip=True, separator=" ") if node is not None else ""


def _absolute(url: str) -> str:
    if url.startswith("//"):
        return "https:" + url
    return url


def parse_product_list(html: str, rank_offset: int = 0) -> list[RawProduct]:
    """목록 페이지에서 상품을 순서대로 뽑는다. 광고 상품과 가격 없는 상품(품절 등)은 건너뛴다."""
    tree = LexborHTMLParser(html)
    products: list[RawProduct] = []

    for item in tree.css("li.prod_item"):
        match = _ITEM_ID.match(item.attributes.get("id") or "")
        if not match:
            continue  # 광고/추천 슬롯
        code = match.group(1)

        name_link = item.css_first("p.prod_name a")
        name = _text(name_link)
        price = parse_price(_text(item.css_first("p.price_sect strong")))
        if not name or price is None:
            continue

        url = (name_link.attributes.get("href") if name_link else None) or (
            f"https://prod.danawa.com/info/?pcode={code}"
        )
        img = item.css_first(".thumb_image img")
        image_url = ""
        if img is not None:
            image_url = img.attributes.get("data-original") or img.attributes.get("src") or ""

        products.append(
            RawProduct(
                code=code,
                name=name,
                price=price,
                rank=rank_offset + len(products) + 1,
                url=_absolute(url),
                image_url=_absolute(image_url),
                spec_text=_text(item.css_first("div.spec_list")),
            )
        )
    return products
