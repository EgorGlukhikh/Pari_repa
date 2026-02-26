from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Realty Lead Core MVP"
    database_url: str = "postgresql+psycopg2://lead_user:lead_pass@localhost:5434/lead_core"
    redis_url: str = "redis://localhost:6380/0"
    call_provider: str = "stub"
    caller_id: str = "+10000000000"
    rq_queue: str = "default"

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

