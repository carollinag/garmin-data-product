"""Persistência local dos tokens do Strava — arquivo JSON com permissão restrita."""

import os
from pathlib import Path

from src.auth.models import AthleteCredentials


class TokenStore:
    def __init__(self, path: str | Path = ".strava_tokens.json") -> None:
        self._path = Path(path)

    def load(self) -> AthleteCredentials | None:
        if not self._path.exists():
            return None
        return AthleteCredentials.model_validate_json(self._path.read_text())

    def save(self, credentials: AthleteCredentials) -> None:
        self._path.write_text(credentials.model_dump_json())
        os.chmod(self._path, 0o600)
