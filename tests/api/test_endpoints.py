"""Testa os endpoints substituindo diretamente o cache do Container (cached_property).

Evita usar unittest.mock.patch aqui: patch precisaria ler o valor "original"
antes de substituir, o que forçaria a construção real do chat_service (e
falharia sem credenciais de LLM configuradas). Escrever direto em
`_container.__dict__` contorna isso sem nunca acionar o getter real.
"""

import pytest
from fastapi.testclient import TestClient

from src.api.main import _container, app
from src.warehouse.interfaces import WarehouseLockedError
from tests.domain_factories import training_summary


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class _FakeChatService:
    def __init__(self, answer: str = "", error: Exception | None = None) -> None:
        self._answer = answer
        self._error = error
        self.received: str | None = None

    def ask(self, question: str) -> str:
        if self._error:
            raise self._error
        self.received = question
        return self._answer

    def run(self):
        if self._error:
            raise self._error
        return training_summary()


@pytest.fixture
def fake_chat():
    """O mesmo fake responde como chat_service (ask) e como training_summary (run)."""

    def install(**kwargs) -> _FakeChatService:
        fake = _FakeChatService(**kwargs)
        _container.__dict__["chat_service"] = fake
        _container.__dict__["training_summary"] = fake
        return fake

    yield install
    _container.__dict__.pop("chat_service", None)
    _container.__dict__.pop("training_summary", None)


def test_health_endpoint_still_works(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ask_endpoint_delegates_to_chat_service(client: TestClient, fake_chat) -> None:
    fake = fake_chat(answer="Sua semana foi ótima!")

    response = client.post("/chat/ask", json={"question": "Como fui?"})

    assert response.status_code == 200
    assert response.json() == {"answer": "Sua semana foi ótima!"}
    assert fake.received == "Como fui?"


def test_summary_endpoint_returns_what_nexa_receives(client: TestClient, fake_chat) -> None:
    fake_chat()

    response = client.get("/summary")

    assert response.status_code == 200
    assert response.json()["current_week"]["run_pace"] == "5:25"


def test_warehouse_being_written_is_503(client: TestClient, fake_chat) -> None:
    fake_chat(error=WarehouseLockedError("lock"))

    response = client.post("/chat/ask", json={"question": "Como fui?"})

    assert response.status_code == 503
