"""Contrato da camada de Authentication. Ver docs/architecture.md — seção 1."""

from typing import Protocol

from src.auth.models import AthleteCredentials


class TokenProvider(Protocol):
    """Único ponto de acesso a tokens do Strava para o resto do sistema."""

    def get_valid_access_token(self, athlete_id: int) -> str: ...

    def handle_oauth_callback(self, code: str, state: str) -> AthleteCredentials: ...

    def refresh_if_needed(self, credentials: AthleteCredentials) -> AthleteCredentials: ...
