"""Implementações concretas de LLMProvider. Cada uma é a única fronteira com

um SDK de IA específico — o resto do sistema só conhece o Protocol.
"""

from anthropic import Anthropic
from openai import AzureOpenAI, OpenAI

from src.config.settings import Settings
from src.llm.prompt_builder import PromptBuilder
from src.models.domain import TrainingSummary

_ANTHROPIC_MAX_TOKENS = 1024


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

    def generate(self, system_prompt: str, user_message: str, summary: TrainingSummary) -> str:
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

    def generate(self, system_prompt: str, user_message: str, summary: TrainingSummary) -> str:
        response = self._client.chat.completions.create(
            model=self._deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "system", "content": self._prompt_builder.summary_context(summary)},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content or ""


class AnthropicProvider:
    """Usa a API da Anthropic (Claude) diretamente — sem passar por camadas

    compatíveis com OpenAI. A API de Mensagens da Anthropic trata `system`
    como parâmetro de nível superior (não uma mensagem), então o resumo
    estruturado vai embutido no turno do usuário, antes da pergunta.
    """

    def __init__(
        self,
        settings: Settings,
        client: Anthropic | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._client = client or Anthropic(api_key=settings.anthropic_api_key)
        self._model = settings.anthropic_model
        self._prompt_builder = prompt_builder or PromptBuilder()

    def generate(self, system_prompt: str, user_message: str, summary: TrainingSummary) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=_ANTHROPIC_MAX_TOKENS,
            system=system_prompt,
            messages=[
                {
                    "role": "user",
                    "content": f"{self._prompt_builder.summary_context(summary)}\n\n{user_message}",
                },
            ],
        )
        return next((block.text for block in response.content if block.type == "text"), "")
