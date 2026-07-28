"""Escolhe a implementação concreta de LLMProvider a partir de settings.llm_provider."""

from src.config.settings import Settings
from src.llm.interfaces import LLMProvider
from src.llm.providers import AzureOpenAIProvider, OpenAIProvider


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "azure_openai":
        return AzureOpenAIProvider(settings)
    return OpenAIProvider(settings)
