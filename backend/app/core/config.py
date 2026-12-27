from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.errors import InvalidLLMConfigError, LLMAuthError
from app.core.llm_providers import (
    PROVIDERS,
    LLMConfig,
    ProviderId,
    resolve_llm_config,
    validate_base_url,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Configuração lida exclusivamente de variáveis de ambiente (ou backend/.env)."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    database_url: str

    llm_provider: ProviderId | None = None
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_supports_vision: bool = True
    llm_timeout_seconds: float = 120
    # Definido pelo docker-compose.yml para alcançar o Ollama e o LM Studio da máquina hospedeira.
    llm_local_host: str | None = None

    max_upload_mb: int = 10
    max_scanned_pages: int = 5

    @property
    def llm(self) -> LLMConfig:
        return resolve_llm_config(
            self.llm_provider,
            self.llm_base_url,
            self.llm_model,
            self.llm_api_key,
            self.llm_supports_vision,
        )

    @property
    def llm_configured(self) -> bool:
        return self.llm.configured

    def with_llm_override(
        self,
        provider: ProviderId | None = None,
        base_url: str | None = None,
        model: str | None = None,
        api_key: SecretStr | None = None,
    ) -> Self:
        """Cópia em memória com o LLM escolhido na requisição; o original não muda."""
        if api_key is not None and not api_key.get_secret_value().strip():
            api_key = None
        if not (provider or base_url or model or api_key):
            return self

        current = self.llm
        if provider is None:
            provider = "custom" if base_url else current.provider
        if base_url:
            base_url = validate_base_url(base_url)
        elif provider == current.provider:
            base_url = current.base_url
        else:
            base_url = PROVIDERS[provider].base_url
        if base_url is None:
            raise InvalidLLMConfigError("Informe a Base URL do provedor personalizado.")

        # A chave e o modelo do servidor só valem para o endereço do servidor: caso contrário,
        # uma requisição poderia enviar a chave do .env a um endereço qualquer.
        same_endpoint = base_url.rstrip("/") == (current.base_url or "").rstrip("/")
        if same_endpoint:
            api_key = api_key or self.llm_api_key
            model = model or current.model
        if not model and not PROVIDERS[provider].models:
            raise InvalidLLMConfigError("Informe o modelo do provedor personalizado.")
        if api_key is None and PROVIDERS[provider].requires_api_key:
            raise LLMAuthError(
                f"Informe a chave de API do provedor {PROVIDERS[provider].label}."
            )
        return self.model_copy(
            update={
                "llm_provider": provider,
                "llm_base_url": base_url,
                "llm_model": model,
                "llm_api_key": api_key,
                "llm_supports_vision": self.llm_supports_vision
                if same_endpoint and model == current.model
                else True,
            }
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
