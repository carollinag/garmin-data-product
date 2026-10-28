from src.chat.service import DefaultChatService
from src.models.domain import TrainingSummary
from tests.domain_factories import training_summary


class _FakeTrainingSummary:
    def run(self) -> TrainingSummary:
        return training_summary()


class _FakeLLMProvider:
    def __init__(self) -> None:
        self.received: tuple[str, str, TrainingSummary] | None = None

    def generate(self, system_prompt: str, user_message: str, summary: TrainingSummary) -> str:
        self.received = (system_prompt, user_message, summary)
        return "Resposta da Nexa."


def test_ask_sends_nexa_prompt_question_and_summary_to_llm() -> None:
    llm = _FakeLLMProvider()
    service = DefaultChatService(_FakeTrainingSummary(), llm)

    answer = service.ask("Como foi minha semana?")

    assert answer == "Resposta da Nexa."
    system_prompt, question, summary = llm.received
    assert "Nexa" in system_prompt
    assert question == "Como foi minha semana?"
    assert summary.current_week.runs == 2
