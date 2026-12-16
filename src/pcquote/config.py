from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """환경변수(PCQUOTE_*) 또는 .env 로 덮어쓸 수 있는 설정."""

    model_config = SettingsConfigDict(env_prefix="PCQUOTE_", env_file=".env", extra="ignore")

    db_path: Path = Path("data/pcquote.db")
    crawl_delay_seconds: float = 1.5
    crawl_max_retries: int = 2
    crawl_timeout_seconds: float = 20.0
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    )


settings = Settings()
