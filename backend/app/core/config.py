from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    use_mock: bool = True

    database_url: str = "sqlite:///./demo.sqlite3"

    openai_api_key: str = ""
    openai_chat_model: str = ""
    openai_embedding_model: str = "text-embedding-3-small"

    anthropic_api_key: str = ""
    claude_model: str = ""

    openrouter_api_key: str = ""
    openrouter_claude_model: str = ""
    openrouter_gemini_model: str = ""

    gemini_api_key: str = ""
    gemini_model: str = ""

    tavily_api_key: str = ""

    judge_provider: str = ""
    judge_model: str = ""

    frontend_origin: str = "http://localhost:3000"

    provider_timeout_seconds: float = Field(default=45, gt=0, le=120)
    provider_max_retries: int = Field(default=2, ge=0, le=4)
    answer_max_tokens: int = 1000
    tavily_max_results_per_query: int = 5
    embedding_batch_size: int = Field(default=64, ge=1, le=128)
    chunk_max_chars: int = Field(default=1200, ge=100, le=5000)

    # Optional limits for Real mode retrieval.
    pipeline_fast_mode: bool = False
    fast_mode_max_claims: int = 8
    fast_mode_max_web_claims: int = 4
    fast_mode_tavily_max_queries: int = 4
    fast_mode_hybrid_top_k: int = 3


@lru_cache
def get_settings() -> Settings:
    return Settings()
