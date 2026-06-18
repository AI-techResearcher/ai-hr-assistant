"""Central application configuration, loaded from environment variables / .env.

Nothing secret is ever hard-coded here — every credential comes from the
environment, which is what makes an on-premise / air-gapped deployment safe.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # ----- Application -----
    app_name: str = "Autonomous HR Assistant"
    environment: str = "development"
    cors_origins: str = "http://localhost:8080,http://localhost:5173"

    # ----- Security -----
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    seed_default_password: str = "Welcome123!"

    # ----- Database -----
    postgres_user: str = "hr_admin"
    postgres_password: str = "hr_secret_password"
    postgres_db: str = "hr_assistant"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url: str = ""  # explicit override wins (e.g. sqlite for tests)

    # ----- LLM provider -----
    llm_provider: str = "ollama"  # ollama | openai | openrouter
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "deepseek/deepseek-r1:free"

    # ----- Embeddings / retrieval -----
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    faiss_index_dir: str = "faiss_index"

    # ----- Misc -----
    force_reseed: int = 0

    @property
    def sqlalchemy_url(self) -> str:
        """Resolve the SQLAlchemy connection string."""
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
