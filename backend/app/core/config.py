from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Configuração lida exclusivamente de variáveis de ambiente (ou backend/.env)."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    database_url: str

    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_supports_vision: bool = True
    llm_timeout_seconds: float = 120

    max_upload_mb: int = 10
    max_scanned_pages: int = 5

    @property
    def llm_configured(self) -> bool:
        return self.llm_api_key is not None and self.llm_model is not None


@lru_cache
def get_settings() -> Settings:
    return Settings()
