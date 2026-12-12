from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Splora360"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "splora360-dev-secret-change-in-production-min-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./splora360.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # Crawler safety & limits
    CRAWLER_MAX_PAGES_LIMIT: int = 200
    CRAWLER_MAX_DEPTH_LIMIT: int = 5
    CRAWLER_REQUEST_TIMEOUT_SEC: int = 15
    CRAWLER_MAX_RESPONSE_BYTES: int = 5 * 1024 * 1024  # 5 MB per page
    CRAWLER_USER_AGENT: str = "Splora360Bot/1.0 (+https://splora360.local/bot)"
    ALLOW_PRIVATE_NETWORK_CRAWLS: bool = False

    # Optional Local Ollama AI
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_DEFAULT_MODEL: str = "llama3.2"

    # Optional Free Cloud OpenAI-Compatible LLM (Groq, Gemini OpenAI endpoint, OpenRouter)
    LLM_API_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""

    # Optional Google Search Console OAuth2
    GSC_CLIENT_ID: str = ""
    GSC_CLIENT_SECRET: str = ""
    GSC_REDIRECT_URI: str = "http://localhost:8000/api/v1/gsc/callback"

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
