from src.config.settings import Settings
from src.services.container import Container, build_container


def _settings(**overrides: object) -> Settings:
    defaults = dict(_env_file=None)
    return Settings(**{**defaults, **overrides})


def test_build_container_does_not_touch_network_or_credentials() -> None:
    container = build_container(_settings())

    assert isinstance(container, Container)


def test_readers_are_cached_and_constructable_without_a_warehouse(tmp_path) -> None:
    container = build_container(_settings(warehouse_path=str(tmp_path / "nope.duckdb")))

    assert container.training_reader is container.training_reader
    assert container.gold_reader is not None
