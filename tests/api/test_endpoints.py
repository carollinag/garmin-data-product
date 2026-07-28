"""Testa os endpoints substituindo diretamente o cache do Container (cached_property).

Evita usar unittest.mock.patch aqui: patch precisaria ler o valor "original"
antes de substituir, o que forçaria a construção real do chat_service (e
falharia sem credenciais de LLM configuradas). Escrever direto em
`_container.__dict__` contorna isso sem nunca acionar o getter real.
"""

import pytest
from fastapi.testclient import TestClient

from src.api.main import _container, app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class _FakeChatService:
    def __init__(self, answer: str) -> None:
        self._answer = answer
        self.received: tuple | None = None

    def ask(self, athlete_id: int, question: str) -> str:
        self.received = (athlete_id, question)
        return self._answer


class _FakeSyncActivities:
    def __init__(self, synced: int) -> None:
        self._synced = synced
        self.received_athlete_id: int | None = None

    def run(self, athlete_id: int, **kwargs: object) -> int:
        self.received_athlete_id = athlete_id
        return self._synced


def test_health_endpoint_still_works(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ask_endpoint_delegates_to_chat_service(client: TestClient) -> None:
    fake_chat = _FakeChatService("Sua semana foi ótima!")
    _container.__dict__["chat_service"] = fake_chat
    try:
        response = client.post("/chat/ask", json={"athlete_id": 42, "question": "Como fui?"})
    finally:
        del _container.__dict__["chat_service"]

    assert response.status_code == 200
    assert response.json() == {"answer": "Sua semana foi ótima!"}
    assert fake_chat.received == (42, "Como fui?")


def test_sync_endpoint_delegates_to_sync_use_case(client: TestClient) -> None:
    fake_sync = _FakeSyncActivities(synced=12)
    _container.__dict__["sync_activities"] = fake_sync
    try:
        response = client.post("/sync/42")
    finally:
        del _container.__dict__["sync_activities"]

    assert response.status_code == 200
    assert response.json() == {"synced": 12}
    assert fake_sync.received_athlete_id == 42
