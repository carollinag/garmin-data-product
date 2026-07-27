"""Sanidade do esqueleto: todos os pacotes importam e a API mínima responde."""

from fastapi.testclient import TestClient

from src.analytics.interfaces import AnalyticsService
from src.api.main import app
from src.auth.interfaces import TokenProvider
from src.chat.interfaces import ChatService
from src.config.settings import Settings, get_settings
from src.database.interfaces import ActivityRepository
from src.llm.interfaces import LLMProvider
from src.mcp.interfaces import StravaDataSource
from src.recommendations.interfaces import RecommendationEngine


def test_settings_load_with_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.llm_provider == "openai"


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_layer_interfaces_are_importable() -> None:
    assert TokenProvider is not None
    assert StravaDataSource is not None
    assert ActivityRepository is not None
    assert AnalyticsService is not None
    assert RecommendationEngine is not None
    assert LLMProvider is not None
    assert ChatService is not None
