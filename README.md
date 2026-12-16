# pcquote — PC 견적 추천

다나와 부품 정보·가격을 바탕으로 **용도(게임/편집/개발/사무)**, **게임 장르**, **예산**에 맞는 조립 PC 견적을 추천하는 웹사이트.

- 웹: FastAPI + Jinja2 + HTMX
- 추천: 규칙 기반 (용도·장르별 예산 배분 + 호환성 검사)
- 데이터: CLI로 수집 → SQLite(`data/pcquote.db`), 웹은 DB만 읽음

## 빠른 시작

```powershell
uv sync
uv run pcquote seed-sample   # 샘플 부품(예시 가격)으로 바로 체험
uv run pcquote serve         # http://127.0.0.1:8000
```

## 부품 데이터 넣기

| 명령 | 설명 |
|---|---|
| `uv run pcquote crawl [-c cpu] [--pages 2]` | 다나와 인기순 목록을 직접 수집 |
| `uv run pcquote import-html <카테고리> <파일...>` | 브라우저에서 저장한 다나와 목록 페이지를 가져오기 |
| `uv run pcquote seed-sample` | 예시 가격의 샘플 데이터 |

카테고리: `cpu`, `mainboard`, `ram`, `gpu`, `ssd`, `psu`, `case`, `cooler`

> **참고:** 다나와는 자동화된 요청을 차단(403 Access Denied)하고 있어 `crawl`이 거부될 수 있습니다.
> 이 경우 차단을 우회하지 않고 중단합니다. 브라우저에서 다나와 카테고리 목록 페이지를 연 뒤
> `Ctrl+S`(웹페이지, HTML만)로 저장하고 `import-html`로 가져오세요.
> 파서 셀렉터(`crawler/parser.py`)는 다나와 목록 구조를 기준으로 작성했지만 실제 저장 페이지로 아직 검증하지 못했습니다.
> 실제 페이지를 `tests/fixtures/danawa/`에 넣고 테스트를 맞춰 주세요.

## 추천 방식

1. 용도별 예산 배분 비율을 정하고, 게임이면 장르별로 비율과 최소 사양을 조정합니다.

   | 장르 | 조정 | 최소 사양 |
   |---|---|---|
   | FPS | CPU +5%, GPU −3% | 램 16GB |
   | AAA·오픈월드 RPG | GPU +8%, CPU −4% | 램 32GB, VRAM 8GB |
   | MMORPG | CPU +5% | 램 32GB |
   | AOS·MOBA | GPU −10% | 램 16GB |
   | 전략·시뮬레이션 | CPU +10%, GPU −10%, X3D CPU 우선 | 램 32GB |
   | 레이싱·비행 시뮬 | CPU +3%, GPU +3% | 램 32GB, VRAM 8GB |

2. 핵심 부품(CPU/GPU) → 메인보드 → 램 → SSD → 파워 → 케이스 → 쿨러 순으로
   배정 예산 안에서 호환되는 부품을 고릅니다. CPU·GPU·램·SSD는 비싼(=성능 좋은) 것,
   메인보드·파워·케이스·쿨러는 배정액 규모에 맞는 인기 제품을 고릅니다.
3. 최소 사양을 못 맞추면 CPU/GPU 몫을 줄여 다시 짜고, 남은 예산으로 CPU/GPU를 업그레이드합니다.
4. 호환성: CPU↔메인보드 소켓, 메인보드↔램 DDR 규격, 메인보드↔케이스 폼팩터, 파워 용량(예상 소비전력 × 1.3, 그래픽카드 권장 파워 이상).

장르 추가·비율 조정은 `src/pcquote/recommender/profiles.py`에서 합니다.

## 구조

```
src/pcquote/
  cli.py              # Typer CLI
  config.py           # 설정 (PCQUOTE_* 환경변수 / .env)
  db.py, models.py    # SQLite + SQLModel (Part, PriceHistory)
  crawler/            # categories, client, parser, specs, pipeline
  recommender/        # profiles, compatibility, engine (순수 로직)
  web/                # FastAPI 앱, 템플릿, 정적 파일
  data/sample_parts.json
tests/                # pytest
```

## 개발

```powershell
uv run pytest
uv run ruff check
uv run pcquote serve --reload
```
