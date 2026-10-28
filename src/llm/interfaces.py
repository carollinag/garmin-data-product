"""Contrato da AI Layer. Ver docs/architecture.md — seção 6 e docs/ai_persona.md.

LLMProvider é a única fronteira com um SDK de IA concreto (OpenAI/Azure OpenAI).
Ele nunca recebe nada além do resumo estruturado — nunca o warehouse, nunca o MCP.
"""

from typing import Protocol

from src.models.domain import TrainingSummary


class LLMProvider(Protocol):
    def generate(self, system_prompt: str, user_message: str, summary: TrainingSummary) -> str: ...
