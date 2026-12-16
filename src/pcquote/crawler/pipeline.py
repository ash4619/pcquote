"""수집 → 파싱 → 정규화 → DB upsert + 가격 이력."""

import json
from collections.abc import Iterable
from datetime import datetime
from importlib.resources import files
from pathlib import Path

from sqlmodel import Session, select

from pcquote.crawler.categories import Category
from pcquote.crawler.client import DanawaClient
from pcquote.crawler.parser import RawProduct, parse_product_list
from pcquote.crawler.specs import normalize
from pcquote.models import Part, PriceHistory, utcnow


def _manufacturer(name: str) -> str:
    return name.split()[0] if name else ""


def upsert_products(
    session: Session,
    category: Category,
    products: Iterable[RawProduct],
    now: datetime | None = None,
) -> int:
    now = now or utcnow()
    count = 0
    for raw in products:
        part = session.exec(select(Part).where(Part.danawa_code == raw.code)).first()
        if part is None:
            part = Part(danawa_code=raw.code, category=category, name=raw.name, price=raw.price)
        part.category = category
        part.name = raw.name
        part.manufacturer = _manufacturer(raw.name)
        part.price = raw.price
        part.popularity_rank = raw.rank
        part.url = raw.url
        part.image_url = raw.image_url
        part.spec_text = raw.spec_text
        part.specs = normalize(category, raw.name, raw.spec_text)
        part.updated_at = now
        session.add(part)
        session.flush()  # part.id 확보
        session.add(PriceHistory(part_id=part.id, price=raw.price, crawled_at=now))
        count += 1
    session.commit()
    return count


def crawl_category(session: Session, client: DanawaClient, category: Category, pages: int) -> int:
    products: list[RawProduct] = []
    for page in range(1, pages + 1):
        html = client.fetch_list_page(category, page)
        page_products = parse_product_list(html, rank_offset=len(products))
        if not page_products:
            break
        products.extend(page_products)
    return upsert_products(session, category, products)


def import_html_files(session: Session, category: Category, paths: Iterable[Path]) -> int:
    """브라우저에서 저장한 다나와 목록 페이지 HTML을 가져온다."""
    products: list[RawProduct] = []
    for path in paths:
        html = path.read_text(encoding="utf-8", errors="replace")
        products.extend(parse_product_list(html, rank_offset=len(products)))
    return upsert_products(session, category, products)


def load_sample_products() -> dict[Category, list[RawProduct]]:
    """패키지에 포함된 샘플 부품 데이터(가격은 예시값)."""
    data = json.loads(files("pcquote.data").joinpath("sample_parts.json").read_text("utf-8"))
    result: dict[Category, list[RawProduct]] = {}
    for category_value, items in data.items():
        category = Category(category_value)
        result[category] = [
            RawProduct(
                code=f"sample-{category_value}-{i}",
                name=item["name"],
                price=item["price"],
                rank=i,
                url="",
                image_url="",
                spec_text=item["spec"],
            )
            for i, item in enumerate(items, start=1)
        ]
    return result


def seed_sample(session: Session) -> int:
    return sum(
        upsert_products(session, category, products) for category, products in load_sample_products().items()
    )
