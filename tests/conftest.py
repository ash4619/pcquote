from pathlib import Path

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from pcquote.crawler.categories import Category
from pcquote.crawler.pipeline import load_sample_products, seed_sample
from pcquote.crawler.specs import normalize
from pcquote.models import Part

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_candidates() -> dict[Category, list[Part]]:
    """DB 없이 만든 샘플 부품 (추천 엔진 단위 테스트용)."""
    return {
        cat: [
            Part(
                danawa_code=r.code,
                category=cat,
                name=r.name,
                price=r.price,
                popularity_rank=r.rank,
                spec_text=r.spec_text,
                specs=normalize(cat, r.name, r.spec_text),
            )
            for r in raws
        ]
        for cat, raws in load_sample_products().items()
    }


@pytest.fixture
def engine():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture
def seeded_session(engine):
    with Session(engine) as session:
        seed_sample(session)
        yield session
