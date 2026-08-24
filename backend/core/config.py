from pathlib import Path
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core
    SECRET_KEY: str = "change-me-in-production-use-a-long-random-string"
    DEBUG: bool = False
    ALLOWED_HOSTS: Union[List[str], str] = ["*"]

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:Ayushi@localhost:5432/ai_engineering_manager"

    # CORS
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "https://ai-engineering-manager-l2g7-r257q0nbr-sakshitiwariiis-projects.vercel.app",
        "https://ai-engineering-manager-eosin.vercel.app",
    ]

    # Storage
    UPLOAD_DIR: str = (
        "C:/ai_engineering_manager/uploads"
        if Path("C:/").exists() and not Path("/tmp").exists()
        else "/tmp/ai_engineering_manager/uploads"
    )
    REPO_DIR: str = (
        "C:/ai_engineering_manager/repos"
        if Path("C:/").exists() and not Path("/tmp").exists()
        else "/tmp/ai_engineering_manager/repos"
    )
    MAX_UPLOAD_SIZE_MB: int = 100

    # LLM (Gemini via OpenAI-compatible endpoint)
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gemini-2.5-flash"
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    LLM_TIMEOUT: int = 120
    LLM_MAX_RETRIES: int = 3

    # JWT
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    ALGORITHM: str = "HS256"

    @property
    def api_key(self) -> str:
        return self.GEMINI_API_KEY or self.OPENAI_API_KEY

    @property
    def model_name(self) -> str:
        return self.OPENAI_MODEL

    @property
    def cors_origin_list(self) -> List[str]:
        if isinstance(self.CORS_ORIGINS, list):
            return self.CORS_ORIGINS
        if isinstance(self.CORS_ORIGINS, str):
            import json
            try:
                parsed = json.loads(self.CORS_ORIGINS)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                pass
            return [item.strip().strip("[]'\"") for item in self.CORS_ORIGINS.split(",") if item.strip()]
        return ["http://localhost:3000"]

    @property
    def async_db_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        
        # Remove query parameters like sslmode/channel_binding from URI so asyncpg doesn't error
        if "?" in url:
            base_url, _ = url.split("?", 1)
            return base_url
        return url

    @property
    def db_connect_args(self) -> dict:
        url = self.DATABASE_URL
        if "sslmode=require" in url or "ssl=require" in url or "neon.tech" in url:
            return {"ssl": "require"}
        return {}


settings = Settings()
