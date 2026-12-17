from pathlib import Path
from functools import lru_cache
from urllib.parse import quote_plus
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=[str(PROJECT_ROOT / ".env"), str(BACKEND_ROOT / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # NVIDIA NIM LLM
    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    NVIDIA_TEMPERATURE: float = 0.0

    # MySQL 8
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_DATABASE: str = "datamind_ai"
    MYSQL_USER: str = "datamind_app"
    MYSQL_PASSWORD: str = ""
    MYSQL_READONLY_USER: str = "datamind_reader"
    MYSQL_READONLY_PASSWORD: str = ""

    # Safety & Limits
    MAX_SQL_RETRIES: int = 2
    MAX_UPLOAD_SIZE_MB: int = 20
    MAX_QUERY_ROWS: int = 1000
    SQL_QUERY_TIMEOUT_SECONDS: int = 15

    # Web / CORS
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Storage paths
    UPLOADS_DIR: Path = BACKEND_ROOT / "uploads"
    REPORTS_DIR: Path = BACKEND_ROOT / "reports"

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.BACKEND_CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_URL and self.FRONTEND_URL not in origins:
            origins.append(self.FRONTEND_URL)
        return origins

    @property
    def app_database_url(self) -> str:
        user = quote_plus(self.MYSQL_USER)
        pw = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{pw}@{self.MYSQL_HOST}:{self.MYSQL_PORT}"
            f"/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )

    @property
    def readonly_database_url(self) -> str:
        user = quote_plus(self.MYSQL_READONLY_USER)
        pw = quote_plus(self.MYSQL_READONLY_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{pw}@{self.MYSQL_HOST}:{self.MYSQL_PORT}"
            f"/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return settings
