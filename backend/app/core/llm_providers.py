"""Catálogo de provedores de LLM compatíveis com o SDK `openai`."""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import SecretStr

from app.core.errors import InvalidLLMConfigError

ProviderId = Literal[
    "nvidia_nim", "groq", "openrouter", "openai", "ollama", "lm_studio", "custom"
]
ProviderKind = Literal["external", "local", "custom"]


@dataclass(frozen=True)
class ModelPreset:
    id: str
    supports_vision: bool


@dataclass(frozen=True)
class ProviderPreset:
    id: ProviderId
    label: str
    kind: ProviderKind
    base_url: str | None
    requires_api_key: bool
    # O SDK exige alguma chave, mesmo quando o servidor não a confere.
    default_api_key: str | None = None
    models: tuple[ModelPreset, ...] = ()


PROVIDERS: dict[ProviderId, ProviderPreset] = {
    preset.id: preset
    for preset in (
        ProviderPreset(
            id="nvidia_nim",
            label="NVIDIA NIM / Nemotron",
            kind="external",
            base_url="https://integrate.api.nvidia.com/v1",
            requires_api_key=True,
            models=(
                ModelPreset("nvidia/nemotron-3.5-super-vl-120b-a12b", supports_vision=True),
                ModelPreset("nvidia/nemotron-3.5-lightning-30b-a3b", supports_vision=False),
            ),
        ),
        ProviderPreset(
            id="groq",
            label="Groq",
            kind="external",
            base_url="https://api.groq.com/openai/v1",
            requires_api_key=True,
            models=(
                ModelPreset("openai/gpt-oss-20b", supports_vision=False),
                ModelPreset("qwen/qwen3.8-27b", supports_vision=True),
            ),
        ),
        ProviderPreset(
            id="openrouter",
            label="OpenRouter",
            kind="external",
            base_url="https://openrouter.ai/api/v1",
            requires_api_key=True,
            models=(
                ModelPreset("nvidia/nemotron-3.5-super-vl:free", supports_vision=True),
                ModelPreset("z-ai/glm-5.3:free", supports_vision=False),
            ),
        ),
        ProviderPreset(
            id="openai",
            label="OpenAI",
            kind="external",
            base_url="https://api.openai.com/v1",
            requires_api_key=True,
            models=(ModelPreset("gpt-5.4-mini", supports_vision=True),),
        ),
        ProviderPreset(
            id="ollama",
            label="Ollama",
            kind="local",
            base_url="http://localhost:11434/v1",
            requires_api_key=False,
            default_api_key="ollama",
            models=(
                ModelPreset("qwen3-vl:4b", supports_vision=True),
                ModelPreset("qwen3:4b", supports_vision=False),
            ),
        ),
        ProviderPreset(
            id="lm_studio",
            label="LM Studio",
            kind="local",
            base_url="http://localhost:1234/v1",
            requires_api_key=False,
            default_api_key="lm-studio",
            models=(
                ModelPreset("qwen/qwen3-vl-4b", supports_vision=True),
                ModelPreset("qwen/qwen3-4b", supports_vision=False),
            ),
        ),
        ProviderPreset(
            id="custom",
            label="Personalizado",
            kind="custom",
            base_url=None,
            requires_api_key=False,
            default_api_key="not-needed",
        ),
    )
}


@dataclass(frozen=True)
class LLMConfig:
    """Configuração efetiva, com os padrões do preset já aplicados."""

    provider: ProviderId
    base_url: str | None
    model: str | None
    api_key: SecretStr | None
    supports_vision: bool

    @property
    def preset(self) -> ProviderPreset:
        return PROVIDERS[self.provider]

    @property
    def configured(self) -> bool:
        return None not in (self.base_url, self.model, self.api_key)


def resolve_llm_config(
    provider: ProviderId | None,
    base_url: str | None,
    model: str | None,
    api_key: SecretStr | None,
    supports_vision: bool = True,
) -> LLMConfig:
    explicit = provider is not None
    if provider is None:
        provider = "custom" if base_url else "openai"
    preset = PROVIDERS[provider]
    if model is None and explicit and preset.models:
        model = preset.models[0].id
    if api_key is None and preset.default_api_key:
        api_key = SecretStr(preset.default_api_key)
    text_only = any(m.id == model and not m.supports_vision for m in preset.models)
    return LLMConfig(
        provider=provider,
        base_url=base_url or preset.base_url,
        model=model,
        api_key=api_key,
        supports_vision=supports_vision and not text_only,
    )


def validate_base_url(url: str) -> str:
    try:
        parts = urlsplit(url.strip())
        valid = parts.scheme in ("http", "https") and parts.hostname and parts.port != 0
    except ValueError:
        valid = False
    if not valid:
        raise InvalidLLMConfigError(
            "Base URL inválida. Use um endereço como https://servidor.com/v1."
        )
    if parts.username or parts.password or parts.query or parts.fragment:
        raise InvalidLLMConfigError(
            "A Base URL não pode conter credenciais nem parâmetros. Envie a chave no campo próprio."
        )
    return urlunsplit(parts).rstrip("/")


def replace_localhost(url: str, host: str | None) -> str:
    """Em um container, `localhost` é o próprio container; `host` aponta para a máquina real."""
    parts = urlsplit(url)
    if not host or parts.hostname not in ("localhost", "127.0.0.1", "::1"):
        return url
    port = f":{parts.port}" if parts.port else ""
    return urlunsplit(parts._replace(netloc=host + port))
