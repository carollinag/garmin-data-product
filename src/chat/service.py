"""Orquestra: pergunta do usuário -> resumo da gold -> LLM -> resposta.

Satisfaz o Protocol ChatService. O resumo vem pronto do `BuildTrainingSummaryUseCase`; aqui só
se junta a persona, a pergunta e o resumo para o LLM.
"""

from src.llm.interfaces import LLMProvider
from src.llm.prompt_builder import PromptBuilder
from src.services.training_summary import BuildTrainingSummaryUseCase


class DefaultChatService:
    def __init__(
        self,
        training_summary: BuildTrainingSummaryUseCase,
        llm_provider: LLMProvider,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._training_summary = training_summary
        self._llm_provider = llm_provider
        self._prompt_builder = prompt_builder or PromptBuilder()

    def ask(self, question: str) -> str:
        summary = self._training_summary.run()
        return self._llm_provider.generate(self._prompt_builder.system_prompt(), question, summary)
