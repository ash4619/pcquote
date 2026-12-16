from pathlib import Path
from typing import Annotated

import typer
from sqlmodel import Session

from pcquote.crawler.categories import Category
from pcquote.crawler.client import BlockedError, DanawaClient
from pcquote.crawler.pipeline import crawl_category, import_html_files, seed_sample
from pcquote.db import get_engine, init_db

app = typer.Typer(help="PC 견적 추천: 다나와 부품 수집과 웹 서버", no_args_is_help=True)


@app.command("init-db")
def init_db_cmd() -> None:
    """DB 테이블을 만든다."""
    init_db()
    typer.echo("DB 준비 완료")


@app.command()
def crawl(
    category: Annotated[
        list[Category] | None, typer.Option("--category", "-c", help="수집할 카테고리 (생략 시 전체)")
    ] = None,
    pages: Annotated[int, typer.Option(min=1, max=10, help="카테고리당 페이지 수")] = 2,
) -> None:
    """다나와 인기순 목록에서 부품 정보와 가격을 수집한다."""
    init_db()
    targets = category or list(Category)
    with DanawaClient() as client, Session(get_engine()) as session:
        for cat in targets:
            try:
                n = crawl_category(session, client, cat, pages)
            except BlockedError as e:
                typer.secho(str(e), fg=typer.colors.RED, err=True)
                raise typer.Exit(1) from e
            typer.echo(f"{cat.label}: {n}개 저장")


@app.command("import-html")
def import_html(
    category: Annotated[Category, typer.Argument(help="저장한 페이지의 카테고리")],
    files: Annotated[list[Path], typer.Argument(exists=True, dir_okay=False, help="저장한 HTML 파일")],
) -> None:
    """브라우저에서 저장한 다나와 목록 페이지(HTML)를 가져온다."""
    init_db()
    with Session(get_engine()) as session:
        n = import_html_files(session, category, files)
    typer.echo(f"{category.label}: {n}개 저장")
    if n == 0:
        typer.secho(
            "상품을 찾지 못했습니다. 다나와 '상품 목록' 페이지를 저장했는지 확인하세요.",
            fg=typer.colors.YELLOW,
        )


@app.command("seed-sample")
def seed_sample_cmd() -> None:
    """예시 가격의 샘플 부품 데이터를 넣는다 (크롤링 없이 바로 체험용)."""
    init_db()
    with Session(get_engine()) as session:
        n = seed_sample(session)
    typer.echo(f"샘플 부품 {n}개 저장 (가격은 실제 시세가 아닌 예시값)")


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: Annotated[bool, typer.Option(help="코드 변경 시 자동 재시작")] = False,
) -> None:
    """웹 서버를 실행한다."""
    import uvicorn

    uvicorn.run("pcquote.web.app:app", host=host, port=port, reload=reload)
