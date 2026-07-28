from src.llm.prompt_builder import PromptBuilder
from src.models.domain import AthleteSummary, Recommendation


def _summary(**overrides: object) -> AthleteSummary:
    defaults = dict(
        weekly_distance_km=42.0,
        weekly_runs=5,
        average_pace="5:18",
        longest_run_km=18.0,
        fatigue_score=71.0,
        recommendations=[
            Recommendation(code="REST", label="Rest tomorrow", severity="medium", context={}),
        ],
    )
    return AthleteSummary(**{**defaults, **overrides})


def test_system_prompt_mentions_nexa_and_core_rules() -> None:
    prompt = PromptBuilder().system_prompt()

    assert "Nexa" in prompt
    assert "Nunca calcule nada" in prompt
    assert "português do Brasil" in prompt


def test_summary_context_embeds_summary_as_json() -> None:
    context = PromptBuilder().summary_context(_summary())

    assert "42.0" in context
    assert "Rest tomorrow" in context
