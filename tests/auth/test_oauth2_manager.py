import time
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from src.auth.models import AthleteCredentials
from src.auth.oauth2_manager import OAuth2Manager
from src.auth.token_store import TokenStore
from src.config.settings import Settings


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        strava_client_id="client-id",
        strava_client_secret="client-secret",
        strava_redirect_uri="http://localhost:8080/callback",
    )


def _token_response(**overrides: object) -> httpx.Response:
    payload = {
        "access_token": "new-access-token",
        "refresh_token": "new-refresh-token",
        "expires_at": int(time.time()) + 21600,
        "athlete": {"id": 42},
        **overrides,
    }
    request = httpx.Request("POST", "https://www.strava.com/oauth/token")
    return httpx.Response(200, json=payload, request=request)


def test_handle_oauth_callback_rejects_mismatched_state(tmp_path: Path) -> None:
    manager = OAuth2Manager(_settings(), TokenStore(tmp_path / "tokens.json"))
    manager.get_authorization_url()

    with pytest.raises(RuntimeError):
        manager.handle_oauth_callback("some-code", "wrong-state")


def test_handle_oauth_callback_exchanges_code_and_persists(tmp_path: Path) -> None:
    token_store = TokenStore(tmp_path / "tokens.json")
    manager = OAuth2Manager(_settings(), token_store)
    authorization_url = manager.get_authorization_url()
    state = authorization_url.split("state=")[-1]

    with patch("src.auth.oauth2_manager.httpx.post", return_value=_token_response()) as mock_post:
        credentials = manager.handle_oauth_callback("auth-code", state)

    mock_post.assert_called_once()
    assert credentials.athlete_id == 42
    assert token_store.load() == credentials


def test_get_valid_access_token_returns_cached_when_not_expired(tmp_path: Path) -> None:
    token_store = TokenStore(tmp_path / "tokens.json")
    token_store.save(
        AthleteCredentials(
            athlete_id=42,
            access_token="still-valid",
            refresh_token="r",
            expires_at=int(time.time()) + 3600,
        )
    )
    manager = OAuth2Manager(_settings(), token_store)

    with patch("src.auth.oauth2_manager.httpx.post") as mock_post:
        token = manager.get_valid_access_token(42)

    mock_post.assert_not_called()
    assert token == "still-valid"


def test_get_valid_access_token_refreshes_when_expiring_soon(tmp_path: Path) -> None:
    token_store = TokenStore(tmp_path / "tokens.json")
    token_store.save(
        AthleteCredentials(
            athlete_id=42,
            access_token="expiring",
            refresh_token="refresh-me",
            expires_at=int(time.time()) + 60,
        )
    )
    manager = OAuth2Manager(_settings(), token_store)

    with patch("src.auth.oauth2_manager.httpx.post", return_value=_token_response()):
        token = manager.get_valid_access_token(42)

    assert token == "new-access-token"
    assert token_store.load().access_token == "new-access-token"


def test_get_valid_access_token_raises_when_no_credentials(tmp_path: Path) -> None:
    manager = OAuth2Manager(_settings(), TokenStore(tmp_path / "tokens.json"))

    with pytest.raises(RuntimeError):
        manager.get_valid_access_token(42)
