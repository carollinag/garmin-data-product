"""Implementação concreta de TokenProvider — fluxo OAuth2 do Strava.

Padrão de referência: docs/architecture.md (seção Authentication) — servidor de
callback local, validação de state (CSRF), tokens persistidos com permissão
restrita e renovação automática com margem de segurança antes da expiração.
"""

import secrets
import time
import webbrowser
from urllib.parse import urlencode

import httpx

from src.auth.callback_server import OAuthCallbackServer
from src.auth.models import AthleteCredentials
from src.auth.token_store import TokenStore
from src.config.settings import Settings

_AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
_TOKEN_URL = "https://www.strava.com/oauth/token"
_SCOPE = "read,activity:read_all"
_EXPIRY_BUFFER_SECONDS = 300


class OAuth2Manager:
    """Satisfaz o Protocol `src.auth.interfaces.TokenProvider`."""

    def __init__(self, settings: Settings, token_store: TokenStore | None = None) -> None:
        self._settings = settings
        self._token_store = token_store or TokenStore()
        self._pending_state: str | None = None

    def get_valid_access_token(self, athlete_id: int) -> str:
        credentials = self._token_store.load()
        if credentials is None or credentials.athlete_id != athlete_id:
            raise RuntimeError(
                f"Nenhum token encontrado para o atleta {athlete_id}. Rode a autorização primeiro."
            )
        credentials = self.refresh_if_needed(credentials)
        return credentials.access_token

    def handle_oauth_callback(self, code: str, state: str) -> AthleteCredentials:
        if state != self._pending_state:
            raise RuntimeError("State inválido no callback — possível tentativa de CSRF.")
        self._pending_state = None

        credentials = self._exchange_code_for_tokens(code)
        self._token_store.save(credentials)
        return credentials

    def refresh_if_needed(self, credentials: AthleteCredentials) -> AthleteCredentials:
        if credentials.expires_at - _EXPIRY_BUFFER_SECONDS > time.time():
            return credentials

        response = httpx.post(
            _TOKEN_URL,
            data={
                "client_id": self._settings.strava_client_id,
                "client_secret": self._settings.strava_client_secret,
                "grant_type": "refresh_token",
                "refresh_token": credentials.refresh_token,
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()

        refreshed = AthleteCredentials(
            athlete_id=credentials.athlete_id,
            access_token=payload["access_token"],
            refresh_token=payload["refresh_token"],
            expires_at=payload["expires_at"],
        )
        self._token_store.save(refreshed)
        return refreshed

    def get_authorization_url(self) -> str:
        self._pending_state = secrets.token_urlsafe(32)
        params = {
            "client_id": self._settings.strava_client_id,
            "redirect_uri": self._settings.strava_redirect_uri,
            "response_type": "code",
            "approval_prompt": "auto",
            "scope": _SCOPE,
            "state": self._pending_state,
        }
        return f"{_AUTHORIZE_URL}?{urlencode(params)}"

    def authorize(self, open_browser: bool = True, timeout: float = 300) -> AthleteCredentials:
        authorization_url = self.get_authorization_url()
        if open_browser:
            webbrowser.open(authorization_url)

        code, state = OAuthCallbackServer().wait_for_callback(timeout=timeout)
        return self.handle_oauth_callback(code, state)

    def _exchange_code_for_tokens(self, code: str) -> AthleteCredentials:
        response = httpx.post(
            _TOKEN_URL,
            data={
                "client_id": self._settings.strava_client_id,
                "client_secret": self._settings.strava_client_secret,
                "code": code,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()

        return AthleteCredentials(
            athlete_id=payload["athlete"]["id"],
            access_token=payload["access_token"],
            refresh_token=payload["refresh_token"],
            expires_at=payload["expires_at"],
        )


def main() -> None:
    from src.config.settings import get_settings

    credentials = OAuth2Manager(get_settings()).authorize()
    print(f"Autorizado com sucesso para o atleta {credentials.athlete_id}.")


if __name__ == "__main__":
    main()
