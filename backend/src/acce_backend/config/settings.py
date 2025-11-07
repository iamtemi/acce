from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class LoggingSettings(BaseModel):
    level: str = Field(default="INFO")


class LLMSettings(BaseModel):
    provider: Literal["openai", "anthropic"] = Field(default="openai")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    openai_model: str = Field(default="gpt-3.5-turbo", alias="OPENAI_MODEL")
    anthropic_model: str = Field(default="claude-3-haiku-20240307", alias="ANTHROPIC_MODEL")
    max_tokens_default: int = Field(default=2048, alias="LLM_MAX_TOKENS_DEFAULT")
    temperature_default: float = Field(default=0.7, alias="LLM_TEMPERATURE_DEFAULT")


class ExternalAPISettings(BaseModel):
    youtube_api_key: str | None = None
    perplexity_api_key: str | None = None
    tavily_api_key: str | None = None


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["development", "staging", "production"] = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    database_url: PostgresDsn = Field(alias="DATABASE_URL")
    projects_root: Path = Field(default=Path("../projects"), alias="PROJECTS_ROOT")
    cache_ttl_days: int = Field(default=30, alias="CACHE_TTL_DAYS")
    learning_batch_day: str = Field(default="sunday", alias="LEARNING_BATCH_DAY")

    llm: LLMSettings = Field(default_factory=LLMSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    external_apis: ExternalAPISettings = Field(default_factory=ExternalAPISettings)


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
