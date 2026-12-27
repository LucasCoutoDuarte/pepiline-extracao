"""Presets, override por requisição e rotas, com um servidor HTTP local no lugar do provedor."""

import json
import logging
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import text

from app.core.config import get_settings
from app.core.errors import InvalidLLMConfigError, LLMAuthError
from app.core.llm_providers import PROVIDERS
from app.main import app
from app.services.llm_parser import LLMParser
from tests import factories
from tests.conftest import make_settings

TEST = "/api/v1/providers/test"
EXTRACT = "/api/v1/documents/extract"
SECRET = "segredo-de-teste-7f3a"
SERVER_SECRET = "segredo-do-servidor-91bc"

EXPECTED = {
    "nvidia_nim": (
        "https://integrate.api.nvidia.com/v1",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        True,
    ),
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-20b", True),
    "openrouter": ("https://openrouter.ai/api/v1", "nvidia/nemotron-3.5-super-vl:free", True),
    "openai": ("https://api.openai.com/v1", "gpt-5.4-mini", True),
    "ollama": ("http://localhost:11434/v1", "qwen3-vl:4b", False),
    "lm_studio": ("http://localhost:1234/v1", "qwen/qwen3-vl-4b", False),
    "custom": (None, None, False),
}


class FakeProvider:
    """Servidor compatível com a OpenAI; guarda as requisições e devolve respostas enfileiradas."""

    def __init__(self) -> None:
        provider = self
        self.requests: list[tuple[str, str | None, dict]] = []
        self.responses: list[tuple[int, dict]] = []

        class Handler(BaseHTTPRequestHandler):
            def _handle(self) -> None:
                size = int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(size)) if size else {}
                provider.requests.append((self.path, self.headers.get("authorization"), body))
                status, payload = provider.responses.pop(0)
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = _handle

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, content: object, status: int = 200) -> None:
        text = content if isinstance(content, str) else json.dumps(content)
        message = {"role": "assistant", "content": text}
        self.responses.append(
            (status, {"choices": [{"index": 0, "finish_reason": "stop", "message": message}]})
        )

    def error(self, status: int, message: str) -> None:
        self.responses.append((status, {"error": {"message": message}}))

    def models(self, *ids: str) -> None:
        self.responses.append((200, {"object": "list", "data": [{"id": i} for i in ids]}))


@pytest.fixture
def provider():
    fake = FakeProvider()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


def use_settings(**values):
    app.dependency_overrides[get_settings] = lambda: make_settings(**values)


def upload(client, key=None, **form):
    files = {"file": ("nota.pdf", factories.text_pdf(), "application/pdf")}
    headers = {"X-LLM-API-Key": key} if key else {}
    return client.post(EXTRACT, files=files, data=form, headers=headers)


# --- Presets e resolução


def test_catalog_has_exactly_the_specified_providers():
    assert set(PROVIDERS) == set(EXPECTED)


@pytest.mark.parametrize("provider_id", EXPECTED)
def test_preset_resolution(provider_id):
    base_url, model, requires_key = EXPECTED[provider_id]
    config = make_settings(llm_provider=provider_id).llm
    assert (config.base_url, config.model) == (base_url, model)
    assert config.preset.requires_api_key is requires_key
    assert (config.api_key is None) is requires_key
    assert config.configured is (provider_id in ("ollama", "lm_studio"))


@pytest.mark.parametrize("provider_id", ["nvidia_nim", "groq", "openrouter", "openai"])
def test_external_preset_only_needs_a_key(provider_id):
    settings = make_settings(llm_provider=provider_id, llm_api_key=SECRET)
    parser = LLMParser(settings)
    assert str(parser.client.base_url).rstrip("/") == EXPECTED[provider_id][0]
    assert parser.client.api_key == SECRET


def test_local_presets_use_the_default_key():
    for provider_id, key in [("ollama", "ollama"), ("lm_studio", "lm-studio")]:
        assert LLMParser(make_settings(llm_provider=provider_id)).client.api_key == key


def test_environment_overrides_the_preset():
    config = make_settings(
        llm_provider="ollama", llm_base_url="http://servidor:9/v1", llm_model="outro"
    ).llm
    assert (config.base_url, config.model) == ("http://servidor:9/v1", "outro")


def test_configuration_without_provider_keeps_working():
    old = make_settings(llm_base_url="http://x/v1", llm_api_key="k", llm_model="m").llm
    assert (old.provider, old.configured) == ("custom", True)
    assert make_settings(llm_api_key="k", llm_model="m").llm.provider == "openai"
    assert make_settings(llm_api_key="k").llm_configured is False


def test_unknown_provider_is_rejected():
    with pytest.raises(ValidationError):
        make_settings(llm_provider="outro")


def test_known_text_model_does_not_support_vision():
    values = {"llm_provider": "nvidia_nim", "llm_api_key": "k"}
    assert make_settings(**values).llm.supports_vision is True
    lightning = "nvidia/nemotron-3.5-lightning-30b-a3b"
    assert make_settings(**values, llm_model=lightning).llm.supports_vision is False
    assert make_settings(**values, llm_supports_vision=False).llm.supports_vision is False


# --- Override


def server_settings():
    return make_settings(llm_provider="groq", llm_api_key=SERVER_SECRET, llm_model="modelo-env")


def test_override_does_not_change_the_server_settings():
    settings = server_settings()
    assert settings.with_llm_override() is settings
    changed = settings.with_llm_override(provider="ollama", model="m")
    assert (changed.llm.provider, changed.llm.model) == ("ollama", "m")
    assert (settings.llm.provider, settings.llm.model) == ("groq", "modelo-env")


def test_partial_override_keeps_provider_and_server_key():
    changed = server_settings().with_llm_override(model="outro").llm
    assert (changed.provider, changed.model) == ("groq", "outro")
    assert changed.api_key.get_secret_value() == SERVER_SECRET
    changed = server_settings().with_llm_override(api_key=SecretStr(SECRET)).llm
    assert (changed.model, changed.api_key.get_secret_value()) == ("modelo-env", SECRET)


@pytest.mark.parametrize(
    "override",
    [
        {"base_url": "http://malicioso.test/v1", "model": "m"},
        {"provider": "custom", "base_url": "http://malicioso.test/v1", "model": "m"},
        {"provider": "ollama", "base_url": "http://malicioso.test/v1"},
        {"provider": "lm_studio"},
    ],
)
def test_server_key_never_goes_to_another_address(override):
    changed = server_settings().with_llm_override(**override)
    assert changed.llm.api_key.get_secret_value() != SERVER_SECRET


@pytest.mark.parametrize(
    "override",
    [
        {"provider": "openai"},
        {"provider": "groq", "base_url": "http://malicioso.test/v1"},
        {"provider": "nvidia_nim", "api_key": SecretStr("  ")},
    ],
)
def test_external_provider_without_key_is_an_auth_error(override):
    with pytest.raises(LLMAuthError, match="Informe a chave"):
        server_settings().with_llm_override(**override)


@pytest.mark.parametrize(
    "base_url",
    [
        "localhost:11434",
        "file:///etc/passwd",
        "http://",
        "http://[quebrado",
        "http://x:porta/v1",
        f"http://usuario:{SECRET}@x/v1",
        f"http://x/v1?key={SECRET}",
    ],
)
def test_invalid_base_url_is_rejected_without_echo(base_url):
    with pytest.raises(InvalidLLMConfigError) as caught:
        make_settings().with_llm_override("custom", base_url, "m")
    assert SECRET not in caught.value.message


def test_custom_provider_needs_address_and_model():
    with pytest.raises(InvalidLLMConfigError, match="Base URL"):
        make_settings().with_llm_override("custom", model="m")
    with pytest.raises(InvalidLLMConfigError, match="modelo"):
        make_settings().with_llm_override("custom", "http://x/v1")


# --- GET /providers


def test_list_providers(client):
    use_settings(llm_provider="nvidia_nim", llm_api_key=SERVER_SECRET)
    response = client.get("/api/v1/providers")
    assert response.status_code == 200
    body = response.json()
    assert {p["id"]: p["base_url"] for p in body["providers"]} == {
        key: value[0] for key, value in EXPECTED.items()
    }
    assert body["providers"][0]["models"] == [
        {"id": "nvidia/nemotron-3.5-super-vl-120b-a12b", "supports_vision": True},
        {"id": "nvidia/nemotron-3.5-lightning-30b-a3b", "supports_vision": False},
    ]
    assert body["active"] == {
        "provider": "nvidia_nim",
        "base_url": EXPECTED["nvidia_nim"][0],
        "model": EXPECTED["nvidia_nim"][1],
        "supports_vision": True,
        "configured": True,
    }
    assert body["api_key_configured"] is True
    assert SERVER_SECRET not in response.text


def test_list_providers_without_configuration(client):
    body = client.get("/api/v1/providers").json()
    assert body["api_key_configured"] is False
    assert body["active"]["configured"] is False


def test_list_providers_hides_credentials_in_the_server_url(client):
    use_settings(llm_base_url=f"http://u:{SECRET}@x/v1", llm_model="m")
    response = client.get("/api/v1/providers")
    assert response.json()["active"]["base_url"] is None
    assert SECRET not in response.text


# --- POST /providers/test


def test_ping_external_provider(client, provider):
    provider.answer("pong")
    body = {"provider": "groq", "base_url": provider.url, "model": "m"}
    result = client.post(TEST, json=body, headers={"X-LLM-API-Key": SECRET}).json()
    assert result.pop("latency_ms") >= 0
    assert result == {"ok": True, "provider": "groq", "model": "m", "error": None}
    path, authorization, sent = provider.requests[0]
    assert (path, authorization) == ("/v1/chat/completions", f"Bearer {SECRET}")
    assert sent["max_tokens"] == 1


def test_ping_retries_without_max_tokens(client, provider):
    provider.error(400, "max_tokens is not supported")
    provider.answer("pong")
    body = {"provider": "custom", "base_url": provider.url, "model": "m"}
    assert client.post(TEST, json=body).json()["ok"] is True
    assert "max_tokens" not in provider.requests[1][2]


@pytest.mark.parametrize(
    ("model", "ok"), [("qwen3:4b", True), ("llama3.2", True), ("inexistente", False)]
)
def test_ping_local_provider_lists_models(client, provider, model, ok):
    provider.models("qwen3:4b", "llama3.2:latest")
    body = {"provider": "ollama", "base_url": provider.url, "model": model}
    result = client.post(TEST, json=body).json()
    assert result["ok"] is ok
    assert provider.requests[0][0] == "/v1/models"
    if not ok:
        assert "ollama pull inexistente" in result["error"]
        assert "qwen3:4b" in result["error"]


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, "recusou a chave"),
        (403, "recusou a chave"),
        (404, "não encontrou o modelo"),
        (429, "Limite de uso"),
        (503, "erro 503"),
    ],
)
def test_ping_reports_actionable_errors(client, provider, status, expected):
    provider.error(status, f"detalhe com {SECRET}")
    body = {"provider": "groq", "base_url": provider.url, "model": "m"}
    response = client.post(TEST, json=body, headers={"X-LLM-API-Key": SECRET})
    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert expected in response.json()["error"]
    assert SECRET not in response.text


@pytest.mark.parametrize(
    ("provider_id", "hint"), [("ollama", "ollama serve"), ("lm_studio", "aba Developer")]
)
def test_local_server_offline(client, provider_id, hint):
    with socket.socket() as sock:  # porta livre: a conexão será recusada
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/v1"
    result = client.post(TEST, json={"provider": provider_id, "base_url": url}).json()
    assert result["ok"] is False
    assert "Sem conexão" in result["error"] and hint in result["error"]
    response = upload(client, provider=provider_id, base_url=url)
    assert (response.status_code, response.json()["code"]) == (503, "LLM_UNAVAILABLE")
    assert hint in response.json()["detail"]


def test_ping_uses_the_server_configuration_by_default(client, provider):
    use_settings(
        llm_provider="groq", llm_base_url=provider.url, llm_api_key=SERVER_SECRET, llm_model="m"
    )
    provider.answer("pong")
    assert client.post(TEST, json={}).json()["ok"] is True
    assert provider.requests[0][1] == f"Bearer {SERVER_SECRET}"


def test_ping_without_configuration(client):
    result = client.post(TEST, json={}).json()
    assert result["ok"] is False
    assert "não configurado" in result["error"]


# --- Override em /documents/extract


def test_extract_with_override(client, provider):
    provider.answer(factories.invoice())
    response = upload(
        client, SECRET, doc_type="invoice", provider="groq", base_url=provider.url, model="m1"
    )
    assert response.status_code == 201
    assert response.json()["llm_model"] == "m1"
    assert provider.requests[0][1] == f"Bearer {SECRET}"
    # O override vale só para aquela requisição.
    assert client.get("/api/v1/providers").json()["api_key_configured"] is False


@pytest.mark.parametrize(
    ("form", "status", "code"),
    [
        ({"provider": "groq"}, 401, "LLM_AUTH_ERROR"),
        ({"provider": "custom"}, 422, "LLM_INVALID_CONFIG"),
        ({"provider": "custom", "base_url": "ftp://x", "model": "m"}, 422, "LLM_INVALID_CONFIG"),
    ],
)
def test_extract_with_invalid_override(client, form, status, code):
    response = upload(client, **form)
    assert (response.status_code, response.json()["code"]) == (status, code)


def test_api_key_is_never_logged_returned_or_stored(client, db, provider, caplog):
    """Percorre sucesso e falhas em que o provedor repete a chave na mensagem de erro."""
    caplog.set_level(logging.DEBUG)
    form = {"provider": "groq", "base_url": provider.url, "model": "m", "doc_type": "invoice"}
    texts = []

    leak = f"Incorrect API key provided: {SECRET}"
    for status in (401, 403, 404, 402):
        provider.error(status, leak)
        texts.append(upload(client, SECRET, **form).text)
    for _ in range(3):
        provider.error(400, leak)
    texts.append(upload(client, SECRET, **form).text)
    provider.answer("{}")
    provider.answer(factories.invoice())
    created = upload(client, SECRET, **form)
    assert created.status_code == 201
    texts += [
        created.text,
        client.get("/api/v1/documents/export", params={"format": "json"}).text,
        client.get("/api/v1/providers").text,
        client.get("/api/v1/health").text,
    ]

    assert all(auth == f"Bearer {SECRET}" for _, auth, _ in provider.requests)
    assert SECRET not in "".join(texts)
    assert "recusou" in caplog.text  # os logs foram mesmo capturados
    assert SECRET not in caplog.text
    row = db.execute(text("SELECT * FROM documents")).mappings().one()
    assert SECRET not in str(dict(row))
