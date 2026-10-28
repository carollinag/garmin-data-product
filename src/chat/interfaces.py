"""Contrato da Chat Interface. Ver docs/architecture.md — seção 7.

Orquestra pergunta -> resumo da gold -> LLM -> resposta. Nunca calcula nem decide nada: as
métricas e as recomendações já vêm prontas do dbt.
"""

from typing import Protocol


class ChatService(Protocol):
    def ask(self, question: str) -> str: ...
