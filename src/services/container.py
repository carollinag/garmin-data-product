"""Composition root — o único lugar do sistema que conhece todas as

implementações concretas ao mesmo tempo. Todo o resto do código só depende
de interfaces (ver docs/architecture.md).

Cada peça é um `cached_property`: construir o Container não toca rede nem
credenciais (seguro para import/testes); só o primeiro uso de cada atributo
constrói a implementação real, então "chat_service" só exige uma chave de
LLM válida quando alguém de fato pergunta algo à Nexa.
"""

from functools import cached_property

from src.chat.interfaces import ChatService
from src.chat.service import DefaultChatService
from src.config.settings import Settings, get_settings
from src.llm.factory import build_llm_provider
from src.llm.interfaces import LLMProvider
from src.services.pipeline_container import PipelineContainer
from src.services.training_summary import BuildTrainingSummaryUseCase


class Container(PipelineContainer):
    """App completo: as peças do pipeline e dos leitores da gold (herdadas) + LLM e chat."""

    @cached_property
    def training_summary(self) -> BuildTrainingSummaryUseCase:
        return BuildTrainingSummaryUseCase(self.training_reader)

    @cached_property
    def llm_provider(self) -> LLMProvider:
        return build_llm_provider(self.settings)

    @cached_property
    def chat_service(self) -> ChatService:
        return DefaultChatService(
            training_summary=self.training_summary, llm_provider=self.llm_provider
        )


def build_container(settings: Settings | None = None) -> Container:
    return Container(settings or get_settings())
