import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import openai
import pytest

from app.core.errors import (
    InvalidLLMConfigError,
    LLMAuthError,
    LLMRateLimitError,
    LLMResponseError,
    LLMUnavailableError,
    VisionNotSupportedError,
)
from app.schemas.documents import Contract, Invoice
from app.services import llm_parser
from app.services.extractor import ExtractedContent
from app.services.llm_parser import LLMParser
from tests import factories
from tests.conftest import make_settings

TEXT = ExtractedContent(text="conteúdo")
IMAGE = ExtractedContent(images=["data:image/jpeg;base64,AAAA"])
REQUEST = httpx.Request("POST", "http://llm.test/v1/chat/completions")


def http_error(cls, status, message="falha", **headers):
    response = httpx.Response(status, request=REQUEST, headers=headers)
    return cls(message, response=response, body=None)


@pytest.fixture
def sleeps(monkeypatch):
    """Registra as esperas em vez de dormir."""
    calls = []
    monkeypatch.setattr(llm_parser.time, "sleep", calls.append)
    return calls


@pytest.fixture
def parser(llm, sleeps):
    return LLMParser(make_settings(llm_api_key="test", llm_model="fake-model"))


def test_manual_type_skips_classification(parser, llm):
    llm.queue(factories.invoice())
    doc_type, data = parser.parse(TEXT, "invoice")
    assert doc_type == "invoice"
    assert isinstance(data, Invoice)
    assert len(llm.calls) == 1


def test_auto_type_classifies_first(parser, llm):
    llm.queue({"doc_type": "contract"}, factories.contract())
    doc_type, data = parser.parse(TEXT)
    assert doc_type == "contract"
    assert isinstance(data, Contract)
    names = [c["response_format"]["json_schema"]["name"] for c in llm.calls]
    assert names == ["DocumentClassification", "Contract"]


def test_requests_strict_json_schema(parser, llm):
    llm.queue(factories.invoice())
    parser.parse(TEXT, "invoice")
    response_format = llm.calls[0]["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert response_format["json_schema"]["schema"] == Invoice.model_json_schema()


def test_retry_sends_validation_errors_back(parser, llm):
    invalid = factories.invoice(total_amount="caro", extra_field=1)
    llm.queue(invalid, factories.invoice())
    _, data = parser.parse(TEXT, "invoice")

    assert data.total_amount == 7539.0
    assert len(llm.calls) == 2
    assistant, feedback = llm.calls[1]["messages"][-2:]
    assert json.loads(assistant["content"]) == invalid
    assert "total_amount" in feedback["content"]
    assert "extra_field" in feedback["content"]


@pytest.mark.parametrize("bad", ["", "não é json", "{}"])
def test_gives_up_after_two_retries(parser, llm, bad):
    llm.queue(bad, bad, bad, factories.invoice())
    with pytest.raises(LLMResponseError):
        parser.parse(TEXT, "invoice")
    assert len(llm.calls) == 3


def test_succeeds_on_last_retry(parser, llm):
    llm.queue("{}", "{}", factories.invoice())
    assert parser.parse(TEXT, "invoice")[0] == "invoice"


def test_null_character_is_removed(parser, llm):
    llm.queue(factories.invoice(issuer_name="Aurora\x00 Ltda."))
    assert parser.parse(TEXT, "invoice")[1].issuer_name == "Aurora Ltda."


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(request=REQUEST),
        openai.APITimeoutError(request=REQUEST),
        http_error(openai.NotFoundError, 404),
        http_error(openai.InternalServerError, 500),
        http_error(openai.APIStatusError, 402),
    ],
)
def test_provider_failure_becomes_unavailable(parser, llm, error):
    llm.queue(error, error)
    with pytest.raises(LLMUnavailableError) as caught:
        parser.parse(TEXT, "invoice")
    assert caught.value.status_code == 503


def test_transient_server_error_is_retried_once(parser, llm, sleeps):
    llm.queue(http_error(openai.InternalServerError, 502), factories.invoice())
    parser.parse(TEXT, "invoice")
    assert sleeps == [1.0]


@pytest.mark.parametrize(
    ("cls", "status"),
    [(openai.AuthenticationError, 401), (openai.PermissionDeniedError, 403)],
)
def test_rejected_key_becomes_auth_error(parser, llm, cls, status):
    llm.queue(http_error(cls, status))
    with pytest.raises(LLMAuthError, match="chave de API") as caught:
        parser.parse(TEXT, "invoice")
    assert caught.value.status_code == 401
    assert len(llm.calls) == 1


# --- Limite de uso (429)


@pytest.mark.parametrize(
    ("headers", "expected"), [({}, [1.0, 2.0]), ({"retry-after": "3"}, [3.0, 3.0])]
)
def test_rate_limit_is_retried_respecting_retry_after(parser, llm, sleeps, headers, expected):
    error = http_error(openai.RateLimitError, 429, **headers)
    llm.queue(error, error, factories.invoice())
    assert parser.parse(TEXT, "invoice")[0] == "invoice"
    assert sleeps == expected


def test_retry_after_accepts_http_date(parser, llm, sleeps):
    soon = format_datetime(datetime.now(UTC) + timedelta(seconds=5), usegmt=True)
    llm.queue(
        http_error(openai.RateLimitError, 429, **{"retry-after": soon}), factories.invoice()
    )
    parser.parse(TEXT, "invoice")
    assert 3 < sleeps[0] <= 5


def test_persistent_rate_limit_becomes_429(parser, llm, sleeps):
    error = http_error(openai.RateLimitError, 429)
    llm.queue(error, error, error, factories.invoice())
    with pytest.raises(LLMRateLimitError) as caught:
        parser.parse(TEXT, "invoice")
    assert caught.value.status_code == 429
    assert len(llm.calls) == 3


def test_long_retry_after_is_reported_without_waiting(parser, llm, sleeps):
    llm.queue(http_error(openai.RateLimitError, 429, **{"retry-after": "120"}))
    with pytest.raises(LLMRateLimitError, match="120 segundos") as caught:
        parser.parse(TEXT, "invoice")
    assert caught.value.extra == {"retry_after": 120.0}
    assert sleeps == []


# --- Fallback de Structured Outputs


def formats(llm):
    return [c.get("response_format", {}).get("type") for c in llm.calls]


def test_falls_back_when_response_format_is_rejected(parser, llm):
    rejected = http_error(openai.BadRequestError, 400, "response_format is not supported")
    llm.queue(rejected, rejected, "Aqui está:\n```json\n" + json.dumps(factories.invoice()) + "\n```")
    _, data = parser.parse(TEXT, "invoice")
    assert data.total_amount == 7539.0
    assert formats(llm) == ["json_schema", "json_object", None]
    # Sem response_format, o schema precisa ir no prompt.
    assert "issuer_tax_id" not in llm.calls[0]["messages"][0]["content"]
    assert "issuer_tax_id" in llm.calls[1]["messages"][0]["content"]
    assert "issuer_tax_id" in llm.calls[2]["messages"][0]["content"]


def test_accepted_format_is_reused_in_the_next_calls(parser, llm):
    rejected = http_error(openai.UnprocessableEntityError, 422)
    llm.queue(rejected, {"doc_type": "contract"}, factories.contract())
    parser.parse(TEXT)
    assert formats(llm) == ["json_schema", "json_object", "json_object"]


def test_openrouter_404_for_unsupported_parameters_falls_back(parser, llm):
    message = "No endpoints found that can handle the requested parameters."
    llm.queue(http_error(openai.NotFoundError, 404, message), factories.invoice())
    parser.parse(TEXT, "invoice")
    assert formats(llm) == ["json_schema", "json_object"]


def test_fallback_keeps_two_retries_with_validation_errors(parser, llm):
    rejected = http_error(openai.BadRequestError, 400)
    llm.queue(rejected, rejected, "sem json", 'quase: {"items": 1}', factories.invoice())
    parser.parse(TEXT, "invoice")
    assert formats(llm) == ["json_schema", "json_object", None, None, None]
    assert "items" in llm.calls[-1]["messages"][-1]["content"]


@pytest.mark.parametrize(
    "template",
    [
        "```json\n%s\n```",
        "Claro! %s Espero ter ajudado.",
        '<think>O formato é {"a": 1} ou {campo}</think>\n%s',
        "{{{ %s",
    ],
)
def test_json_is_extracted_from_text(parser, llm, template):
    llm.queue(template.replace("%s", json.dumps(factories.invoice())))
    assert parser.parse(TEXT, "invoice")[1].total_amount == 7539.0
    assert len(llm.calls) == 1


# --- Configuração do cliente


@pytest.mark.parametrize("key", ["chave\ncom quebra", "chávê"])
def test_malformed_key_is_rejected_without_echo(llm, key):
    with pytest.raises(LLMAuthError) as caught:
        LLMParser(make_settings(llm_api_key=key, llm_model="m"))
    assert key not in caught.value.message


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1"])
def test_localhost_is_replaced_inside_docker(llm, host):
    values = {"llm_provider": "custom", "llm_model": "m", "llm_base_url": f"http://{host}:1234/v1"}
    assert LLMParser(make_settings(**values)).base_url == f"http://{host}:1234/v1"
    in_docker = make_settings(**values, llm_local_host="host.docker.internal")
    assert LLMParser(in_docker).base_url == "http://host.docker.internal:1234/v1"


def test_non_completion_body_becomes_config_error(parser, llm):
    llm.chat.completions.create = lambda **_: "<html>página qualquer</html>"
    with pytest.raises(InvalidLLMConfigError, match="Base URL"):
        parser.parse(TEXT, "invoice")


def test_images_are_sent_as_image_url(parser, llm):
    llm.queue(factories.invoice())
    parser.parse(IMAGE, "invoice")
    parts = llm.calls[0]["messages"][1]["content"]
    assert parts[1] == {"type": "image_url", "image_url": {"url": IMAGE.images[0]}}


def test_model_without_vision_is_rejected_before_calling(llm):
    parser = LLMParser(
        make_settings(llm_api_key="test", llm_model="text-only", llm_supports_vision=False)
    )
    with pytest.raises(VisionNotSupportedError, match="não suporta visão"):
        parser.parse(IMAGE, "invoice")
    assert llm.calls == []


def test_bad_request_depends_on_content(parser, llm):
    error = http_error(openai.BadRequestError, 400)
    llm.queue(*[error] * 6)  # cada chamada esgota os 3 formatos
    with pytest.raises(VisionNotSupportedError):
        parser.parse(IMAGE, "invoice")
    with pytest.raises(LLMResponseError):
        parser.parse(TEXT, "invoice")


@pytest.mark.parametrize("missing", ["llm_api_key", "llm_model"])
def test_missing_configuration_is_unavailable(missing):
    values = {"llm_api_key": "test", "llm_model": "m", missing: None}
    with pytest.raises(LLMUnavailableError, match="não configurado"):
        LLMParser(make_settings(**values))
