import json

import httpx
import openai
import pytest

from app.core.errors import LLMResponseError, LLMUnavailableError, VisionNotSupportedError
from app.schemas.documents import Contract, Invoice
from app.services.extractor import ExtractedContent
from app.services.llm_parser import LLMParser
from tests import factories
from tests.conftest import make_settings

TEXT = ExtractedContent(text="conteúdo")
IMAGE = ExtractedContent(images=["data:image/jpeg;base64,AAAA"])
REQUEST = httpx.Request("POST", "http://llm.test/v1/chat/completions")


def http_error(cls, status):
    return cls("falha", response=httpx.Response(status, request=REQUEST), body=None)


@pytest.fixture
def parser(llm):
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
        http_error(openai.RateLimitError, 429),
        http_error(openai.AuthenticationError, 401),
        http_error(openai.NotFoundError, 404),
        http_error(openai.InternalServerError, 500),
    ],
)
def test_provider_failure_becomes_unavailable(parser, llm, error):
    llm.queue(error)
    with pytest.raises(LLMUnavailableError) as caught:
        parser.parse(TEXT, "invoice")
    assert caught.value.status_code == 503


def test_non_completion_body_becomes_unavailable(parser, llm):
    llm.chat.completions.create = lambda **_: "<html>página qualquer</html>"
    with pytest.raises(LLMUnavailableError):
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
    llm.queue(error, error)
    with pytest.raises(VisionNotSupportedError):
        parser.parse(IMAGE, "invoice")
    with pytest.raises(LLMResponseError):
        parser.parse(TEXT, "invoice")


@pytest.mark.parametrize("missing", ["llm_api_key", "llm_model"])
def test_missing_configuration_is_unavailable(missing):
    values = {"llm_api_key": "test", "llm_model": "m", missing: None}
    with pytest.raises(LLMUnavailableError, match="não configurado"):
        LLMParser(make_settings(**values))
