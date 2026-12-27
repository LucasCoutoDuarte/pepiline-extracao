import time

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import AppError
from app.core.llm_providers import PROVIDERS, ProviderId, ProviderKind, validate_base_url
from app.routes.documents import AppSettings, LLMApiKey
from app.services.llm_parser import LLMParser

router = APIRouter(prefix="/providers", tags=["providers"])


class ModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supports_vision: bool


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: ProviderId
    label: str
    kind: ProviderKind
    base_url: str | None
    requires_api_key: bool
    models: list[ModelOut]


class ActiveProviderOut(BaseModel):
    provider: ProviderId
    base_url: str | None
    model: str | None
    supports_vision: bool
    configured: bool


class ProvidersOut(BaseModel):
    providers: list[ProviderOut]
    active: ActiveProviderOut
    api_key_configured: bool


class ProviderTestIn(BaseModel):
    """Campos omitidos usam a configuração do servidor ou o padrão do preset."""

    provider: ProviderId | None = None
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)


class ProviderTestOut(BaseModel):
    ok: bool
    latency_ms: int
    provider: ProviderId
    model: str | None
    error: str | None


@router.get("", response_model=ProvidersOut)
def list_providers(settings: AppSettings) -> dict[str, object]:
    config = settings.llm
    try:
        base_url = validate_base_url(config.base_url) if config.base_url else None
    except AppError:
        base_url = None  # um endereço inválido no .env pode conter credenciais
    return {
        "providers": list(PROVIDERS.values()),
        "active": {
            "provider": config.provider,
            "base_url": base_url,
            "model": config.model,
            "supports_vision": config.supports_vision,
            "configured": config.configured,
        },
        "api_key_configured": settings.llm_api_key is not None,
    }


@router.post("/test", response_model=ProviderTestOut)
def test_provider(
    body: ProviderTestIn, settings: AppSettings, api_key: LLMApiKey = None
) -> ProviderTestOut:
    provider, model, error = body.provider or settings.llm.provider, body.model, None
    started = time.perf_counter()
    try:
        settings = settings.with_llm_override(body.provider, body.base_url, body.model, api_key)
        provider, model = settings.llm.provider, settings.llm.model
        LLMParser(settings).ping()
    except AppError as exc:
        error = exc.message
    return ProviderTestOut(
        ok=error is None,
        latency_ms=round((time.perf_counter() - started) * 1000),
        provider=provider,
        model=model,
        error=error,
    )
