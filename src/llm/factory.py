"""Escolhe a implementação concreta de LLMProvider a partir de settings.llm_provider."""

from src.config.settings import Settings
from src.llm.interfaces import LLMProvider
from src.llm.providers import AnthropicProvider, AzureOpenAIProvider, OpenAIProvider


def is_llm_configured(settings: Settings) -> bool:
    """Há chave (e, no Azure, endpoint e deployment) para o provedor escolhido."""
    if settings.llm_provider == "azure_openai":
        return bool(
            settings.azure_openai_api_key
            and settings.azure_openai_endpoint
            and settings.azure_openai_deployment
        )
    if settings.llm_provider == "anthropic":
        return bool(settings.anthropic_api_key)
    return bool(settings.openai_api_key)


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "azure_openai":
        return AzureOpenAIProvider(settings)
    if settings.llm_provider == "anthropic":
        return AnthropicProvider(settings)
    return OpenAIProvider(settings)
