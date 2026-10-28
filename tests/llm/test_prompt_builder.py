from src.llm.prompt_builder import PromptBuilder
from tests.domain_factories import training_summary


def test_system_prompt_mentions_nexa_and_core_rules() -> None:
    prompt = PromptBuilder().system_prompt()

    assert "Nexa" in prompt
    assert "Nunca calcule nada" in prompt
    assert "português do Brasil" in prompt
    assert "Strava" not in prompt


def test_system_prompt_explains_how_to_read_the_summary() -> None:
    prompt = PromptBuilder().system_prompt()

    assert "is_complete_week" in prompt
    assert "observed_value" in prompt


def test_summary_context_embeds_summary_as_json() -> None:
    context = PromptBuilder().summary_context(training_summary())

    assert '"run_distance_km": 9.4' in context
    assert "Priorize recuperação nos próximos dias" in context
    assert "Mobilidade de tornozelo na parede" in context
