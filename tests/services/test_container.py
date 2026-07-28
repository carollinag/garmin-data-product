from src.config.settings import Settings
from src.services.container import Container, build_container


def _settings(**overrides: object) -> Settings:
    defaults = dict(_env_file=None)
    return Settings(**{**defaults, **overrides})


def test_build_container_does_not_touch_network_or_credentials() -> None:
    container = build_container(_settings())

    assert isinstance(container, Container)


def test_activity_repository_is_cached_across_accesses() -> None:
    container = build_container(_settings())

    assert container.activity_repository is container.activity_repository


def test_analytics_and_recommendation_services_are_constructable_without_credentials() -> None:
    container = build_container(_settings())

    assert container.analytics_service is not None
    assert container.recommendation_engine is not None
