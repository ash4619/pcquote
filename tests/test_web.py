import pytest
from fastapi.testclient import TestClient

from pcquote.db import get_session
from pcquote.web.app import create_app


@pytest.fixture
def client(seeded_session):
    app = create_app()
    app.dependency_overrides[get_session] = lambda: seeded_session
    return TestClient(app)  # with 블록 없이 쓰면 lifespan(init_db)이 실행되지 않는다


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "견적 추천받기" in r.text
    assert "전략·시뮬레이션" in r.text  # 기본 용도(게임)라 장르 선택이 보인다
    assert "샘플 데이터" in r.text


def test_genre_partial(client):
    assert "FPS" in client.get("/genres", params={"purpose": "gaming"}).text
    assert "FPS" not in client.get("/genres", params={"purpose": "office"}).text


def test_quote_with_genre(client):
    r = client.post("/quote", data={"purpose": "gaming", "genre": "fps", "budget_manwon": "150"})
    assert r.status_code == 200
    assert "게임 · FPS 견적" in r.text
    assert "그래픽카드" in r.text and "합계" in r.text


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"purpose": "gaming", "budget_manwon": "abc"}, "숫자"),
        ({"purpose": "gaming", "budget_manwon": "0"}, "1만원"),
        ({"purpose": "nope", "budget_manwon": "100"}, "용도"),
        ({"purpose": "gaming", "budget_manwon": "30"}, "최소"),
    ],
)
def test_quote_errors_are_friendly(client, data, message):
    r = client.post("/quote", data=data)
    assert r.status_code == 200
    assert 'role="alert"' in r.text
    assert message in r.text
