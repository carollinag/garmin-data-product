from types import SimpleNamespace
from unittest.mock import MagicMock

from src.config.settings import Settings
from src.llm.factory import build_llm_provider
from src.llm.providers import AnthropicProvider, AzureOpenAIProvider, OpenAIProvider
from src.models.domain import AthleteSummary, Recommendation


def _settings(**overrides: object) -> Settings:
    defaults = dict(_env_file=None)
    return Settings(**{**defaults, **overrides})


def _summary() -> AthleteSummary:
    return AthleteSummary(
        period_distance_km=42.0,
        period_runs=5,
        average_pace="5:18",
        longest_run_km=18.0,
        fatigue_score=71.0,
        recommendations=[
            Recommendation(code="REST", label="Rest tomorrow", severity="medium", context={}),
        ],
    )


def _fake_client(content: str) -> MagicMock:
    client = MagicMock()
    choice = SimpleNamespace(message=SimpleNamespace(content=content))
    client.chat.completions.create.return_value = SimpleNamespace(choices=[choice])
    return client


def test_openai_provider_returns_model_response() -> None:
    client = _fake_client("Você correu 42 km essa semana.")
    provider = OpenAIProvider(_settings(openai_model="gpt-4o-mini"), client=client)

    result = provider.generate("system prompt", "Como foi minha semana?", _summary())

    assert result == "Você correu 42 km essa semana."
    call_kwargs = client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "gpt-4o-mini"
    assert [m["role"] for m in call_kwargs["messages"]] == ["system", "system", "user"]
    assert call_kwargs["messages"][-1]["content"] == "Como foi minha semana?"


def test_azure_openai_provider_uses_deployment_as_model() -> None:
    client = _fake_client("Resposta da Nexa.")
    provider = AzureOpenAIProvider(_settings(azure_openai_deployment="nexa-gpt4o"), client=client)

    result = provider.generate("system prompt", "pergunta", _summary())

    assert result == "Resposta da Nexa."
    assert client.chat.completions.create.call_args.kwargs["model"] == "nexa-gpt4o"


def test_anthropic_provider_returns_model_response() -> None:
    client = MagicMock()
    text_block = SimpleNamespace(type="text", text="Você correu 42 km essa semana.")
    client.messages.create.return_value = SimpleNamespace(content=[text_block])
    provider = AnthropicProvider(_settings(anthropic_model="claude-sonnet-5"), client=client)

    result = provider.generate("system prompt", "Como foi minha semana?", _summary())

    assert result == "Você correu 42 km essa semana."
    call_kwargs = client.messages.create.call_args.kwargs
    assert call_kwargs["model"] == "claude-sonnet-5"
    assert call_kwargs["system"] == "system prompt"
    assert len(call_kwargs["messages"]) == 1
    assert call_kwargs["messages"][0]["role"] == "user"
    assert call_kwargs["messages"][0]["content"].endswith("Como foi minha semana?")


def test_anthropic_provider_ignores_non_text_blocks() -> None:
    client = MagicMock()
    client.messages.create.return_value = SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking="..."),
            SimpleNamespace(type="text", text="Resposta final."),
        ]
    )
    provider = AnthropicProvider(_settings(), client=client)

    result = provider.generate("system prompt", "pergunta", _summary())

    assert result == "Resposta final."


def test_build_llm_provider_returns_openai_by_default() -> None:
    provider = build_llm_provider(_settings(llm_provider="openai", openai_api_key="test-key"))

    assert isinstance(provider, OpenAIProvider)


def test_build_llm_provider_returns_azure_when_configured() -> None:
    provider = build_llm_provider(
        _settings(llm_provider="azure_openai", azure_openai_api_key="test-key")
    )

    assert isinstance(provider, AzureOpenAIProvider)


def test_build_llm_provider_returns_anthropic_when_configured() -> None:
    provider = build_llm_provider(
        _settings(llm_provider="anthropic", anthropic_api_key="test-key")
    )

    assert isinstance(provider, AnthropicProvider)
