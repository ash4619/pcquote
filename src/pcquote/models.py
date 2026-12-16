from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


class Part(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    danawa_code: str = Field(unique=True, index=True)
    category: str = Field(index=True)  # crawler.categories.Category 값
    name: str
    manufacturer: str = ""
    price: int
    popularity_rank: int = 9999  # 다나와 인기순 목록에서의 순위 (작을수록 인기)
    url: str = ""
    image_url: str = ""
    spec_text: str = ""  # 다나와 원본 스펙 문자열
    # specs.normalize()가 뽑아낸 정규화 값 (socket, ddr, form_factor, wattage, ...)
    specs: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    updated_at: datetime = Field(default_factory=utcnow)


class PriceHistory(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    part_id: int = Field(foreign_key="part.id", index=True)
    price: int
    crawled_at: datetime = Field(default_factory=utcnow)
