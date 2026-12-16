"""다나와 HTTP 클라이언트: 요청 간 지연, 재시도, 차단 감지."""

import time

import httpx

from pcquote.config import settings
from pcquote.crawler.categories import Category

LIST_URL = "https://prod.danawa.com/list/"


class BlockedError(RuntimeError):
    """사이트가 자동 요청을 거부했을 때(403 / Access Denied). 우회하지 않고 중단한다."""


class DanawaClient:
    def __init__(self, client: httpx.Client | None = None, delay: float | None = None) -> None:
        self._client = client or httpx.Client(
            headers={
                "User-Agent": settings.user_agent,
                "Accept-Language": "ko-KR,ko;q=0.9",
            },
            timeout=settings.crawl_timeout_seconds,
            follow_redirects=True,
        )
        self._delay = settings.crawl_delay_seconds if delay is None else delay
        self._last_request = 0.0

    def __enter__(self) -> "DanawaClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self._client.close()

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self._delay:
            time.sleep(self._delay - elapsed)
        self._last_request = time.monotonic()

    def fetch_list_page(self, category: Category, page: int = 1) -> str:
        """인기순 목록 페이지 HTML. (page 파라미터 방식은 실제 사이트에서 재확인 필요)"""
        params = {"cate": category.danawa_code}
        if page > 1:
            params["page"] = str(page)

        last_error: Exception | None = None
        for _ in range(settings.crawl_max_retries + 1):
            self._wait()
            try:
                resp = self._client.get(LIST_URL, params=params)
            except httpx.TransportError as e:
                last_error = e
                continue
            if resp.status_code == 403 or "Access Denied" in resp.text[:500]:
                raise BlockedError(
                    "다나와가 자동 요청을 거부했습니다(403). 브라우저에서 목록 페이지를 저장한 뒤 "
                    "`pcquote import-html`로 가져오세요."
                )
            if resp.status_code >= 500:
                last_error = httpx.HTTPStatusError(
                    f"server error {resp.status_code}", request=resp.request, response=resp
                )
                continue
            resp.raise_for_status()
            return resp.text
        raise RuntimeError(f"다나와 요청 실패: {last_error}")
