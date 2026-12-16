from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import Engine, func
from sqlmodel import Session, SQLModel, create_engine, select

from pcquote.config import settings
from pcquote.crawler.categories import Category
from pcquote.models import Part

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        settings.db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{settings.db_path}")
    return _engine


def init_db(engine: Engine | None = None) -> None:
    SQLModel.metadata.create_all(engine or get_engine())


def get_session() -> Iterator[Session]:
    """FastAPI 의존성으로 쓰는 세션 생성기."""
    with Session(get_engine()) as session:
        yield session


def parts_by_category(session: Session) -> dict[Category, list[Part]]:
    grouped: dict[Category, list[Part]] = {c: [] for c in Category}
    for part in session.exec(select(Part)):
        try:
            grouped[Category(part.category)].append(part)
        except ValueError:
            continue
    return grouped


def last_updated(session: Session) -> datetime | None:
    """마지막 수집 시각 (로컬 시간대로 변환)."""
    part = session.exec(select(Part).order_by(Part.updated_at.desc()).limit(1)).first()  # type: ignore[attr-defined]
    if part is None:
        return None
    value = part.updated_at
    if value.tzinfo is None:  # SQLite가 시간대 없이 돌려주는 경우 UTC로 간주
        value = value.replace(tzinfo=UTC)
    return value.astimezone()


def part_counts(session: Session) -> dict[Category, int]:
    rows = session.exec(select(Part.category, func.count()).group_by(Part.category)).all()
    counts = {c: 0 for c in Category}
    for category, count in rows:
        if category in counts:
            counts[Category(category)] = count
    return counts
