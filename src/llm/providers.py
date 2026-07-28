"""Implementações concretas de LLMProvider. Cada uma é a única fronteira com

um SDK de IA específico — o resto do sistema só conhece o Protocol.
"""

from openai import AzureOpenAI, OpenAI

from src.config.settings import Settings
from src.llm.prompt_builder import PromptBuilder
from src.models.domain import AthleteSummary


class OpenAIProvider:
    def __init__(
        self,
        settings: Settings,
        client: OpenAI | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._client = client or OpenAI(api_key=settings.openai_api_key)
        self._model = settings.openai_model
        self._prompt_builder = prompt_builder or PromptBuilder()

    def generate(self, system_prompt: str, user_message: str, summary: AthleteSummary) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "system", "content": self._prompt_builder.summary_context(summary)},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content or ""


class AzureOpenAIProvider:
    def __init__(
        self,
        settings: Settings,
        client: AzureOpenAI | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._client = client or AzureOpenAI(
            api_key=settings.azure_openai_api_key,
            azure_endpoint=settings.azure_openai_endpoint,
            api_version=settings.azure_openai_api_version,
        )
        self._deployment = settings.azure_openai_deployment
        self._prompt_builder = prompt_builder or PromptBuilder()

    def generate(self, system_prompt: str, user_message: str, summary: AthleteSummary) -> str:
        response = self._client.chat.completions.create(
            model=self._deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "system", "content": self._prompt_builder.summary_context(summary)},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content or ""
