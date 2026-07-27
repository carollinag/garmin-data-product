"""Contrato da Chat Interface. Ver docs/architecture.md — seção 7.

Orquestra pergunta -> Analytics/Recommendations -> LLM -> resposta. Nunca fala
com MCP/Strava diretamente.
"""

from typing import Protocol


class ChatService(Protocol):
    def ask(self, athlete_id: int, question: str) -> str: ...
