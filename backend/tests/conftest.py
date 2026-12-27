import json
import os
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, event
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import app
from app.services import llm_parser

# SQLite em memória por padrão; o CI define TEST_DATABASE_URL para usar o PostgreSQL.
# Atenção: as tabelas desse banco são apagadas a cada teste.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")


def make_settings(**overrides) -> Settings:
    values = {
        "database_url": TEST_DATABASE_URL,
        "llm_provider": None,
        "llm_local_host": None,
        "llm_api_key": None,
        "llm_model": None,
        "llm_base_url": None,
        "llm_supports_vision": True,
        "max_upload_mb": 1,
        **overrides,
    }
    return Settings(_env_file=None, **values)


@pytest.fixture
def db() -> Iterator[Session]:
    options = {}
    if TEST_DATABASE_URL.startswith("sqlite"):
        options = {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
    engine = create_engine(
        TEST_DATABASE_URL, json_serializer=lambda v: json.dumps(v, ensure_ascii=False), **options
    )
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: make_settings()
    yield TestClient(app, base_url="http://localhost")
    app.dependency_overrides.clear()


@pytest.fixture
def with_llm(client: TestClient) -> None:
    """Faz a API usar um LLM configurado (o cliente OpenAI vem da fixture `llm`)."""
    app.dependency_overrides[get_settings] = lambda: make_settings(
        llm_api_key="test", llm_model="fake-model"
    )


class FakeLLM:
    """Substitui o cliente OpenAI: devolve (ou lança) as respostas enfileiradas."""

    def __init__(self) -> None:
        self.responses: list[object] = []
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def queue(self, *responses: object) -> None:
        self.responses.extend(responses)

    def _create(self, **kwargs) -> SimpleNamespace:
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        content = response if isinstance(response, str) else json.dumps(response)
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.fixture
def llm(monkeypatch: pytest.MonkeyPatch) -> FakeLLM:
    fake = FakeLLM()
    monkeypatch.setattr(llm_parser, "OpenAI", lambda **_: fake)
    return fake
