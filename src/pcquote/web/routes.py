from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from pcquote.crawler.categories import Category
from pcquote.db import get_session, last_updated, part_counts, parts_by_category
from pcquote.models import Part
from pcquote.recommender import GameGenre, Purpose, RecommendationError, recommend

MAX_BUDGET_MANWON = 10_000  # 1억

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.filters["won"] = lambda v: f"{v:,}원"
templates.env.filters["pct"] = lambda v: f"{v * 100:.0f}%"

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


def _uses_sample_data(session: Session) -> bool:
    stmt = select(Part.id).where(Part.danawa_code.startswith("sample-")).limit(1)  # type: ignore[attr-defined]
    return session.exec(stmt).first() is not None


@router.get("/", response_class=HTMLResponse)
def index(request: Request, session: SessionDep) -> HTMLResponse:
    counts = part_counts(session)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "purposes": list(Purpose),
            "genres": list(GameGenre),
            "show_genres": True,  # 기본 용도가 게임
            "counts": counts,
            "total_parts": sum(counts.values()),
            "last_updated": last_updated(session),
            "sample_data": _uses_sample_data(session),
        },
    )


@router.get("/genres", response_class=HTMLResponse)
def genres(request: Request, purpose: str = Purpose.GAMING) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "partials/genre.html",
        {"genres": list(GameGenre), "show_genres": purpose == Purpose.GAMING},
    )


def _error(request: Request, message: str) -> HTMLResponse:
    return templates.TemplateResponse(request, "partials/error.html", {"message": message})


@router.post("/quote", response_class=HTMLResponse)
def quote(
    request: Request,
    session: SessionDep,
    purpose: Annotated[str, Form()],
    budget_manwon: Annotated[str, Form()],
    genre: Annotated[str, Form()] = "",
) -> HTMLResponse:
    # HTMX는 4xx 응답을 화면에 넣지 않으므로 검증 오류도 200 + 안내 문구로 돌려준다.
    try:
        purpose_value = Purpose(purpose)
    except ValueError:
        return _error(request, "용도를 선택해 주세요.")
    try:
        manwon = int(budget_manwon.replace(",", "").strip())
    except ValueError:
        return _error(request, "예산을 숫자(만원 단위)로 입력해 주세요.")
    if not 1 <= manwon <= MAX_BUDGET_MANWON:
        return _error(request, f"예산은 1만원 ~ {MAX_BUDGET_MANWON:,}만원 사이로 입력해 주세요.")

    genre_value = None
    if purpose_value is Purpose.GAMING and genre:
        try:
            genre_value = GameGenre(genre)
        except ValueError:
            return _error(request, "알 수 없는 게임 장르입니다.")

    try:
        result = recommend(purpose_value, manwon * 10_000, parts_by_category(session), genre_value)
    except RecommendationError as e:
        return _error(request, str(e))

    ratios = [
        (Category(c), r) for c, r in sorted(result.profile.ratios.items(), key=lambda x: -x[1]) if r > 0
    ]
    return templates.TemplateResponse(request, "partials/quote.html", {"quote": result, "ratios": ratios})
