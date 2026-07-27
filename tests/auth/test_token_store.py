from pathlib import Path

from src.auth.models import AthleteCredentials
from src.auth.token_store import TokenStore


def _credentials(**overrides: object) -> AthleteCredentials:
    defaults = {"athlete_id": 42, "access_token": "a", "refresh_token": "r", "expires_at": 1}
    return AthleteCredentials(**{**defaults, **overrides})


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    store = TokenStore(tmp_path / "tokens.json")
    credentials = _credentials()

    store.save(credentials)

    assert store.load() == credentials


def test_load_returns_none_when_missing(tmp_path: Path) -> None:
    store = TokenStore(tmp_path / "missing.json")

    assert store.load() is None


def test_save_sets_restrictive_permissions(tmp_path: Path) -> None:
    path = tmp_path / "tokens.json"
    store = TokenStore(path)

    store.save(_credentials())

    assert (path.stat().st_mode & 0o777) == 0o600
