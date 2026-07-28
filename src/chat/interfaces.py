"""Contrato da Chat Interface. Ver docs/architecture.md — seção 7.

Orquestra pergunta -> Analytics/Recommendations -> LLM -> resposta. Nunca fala
com MCP/Strava diretamente.
"""

from typing import Protocol

from src.models.domain import AthleteSummary


class ChatService(Protocol):
    def ask(self, athlete_id: int, question: str, period_days: int = 7) -> str: ...

    def build_summary(self, athlete_id: int, period_days: int = 7) -> AthleteSummary: ...
