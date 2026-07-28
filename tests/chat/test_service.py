from datetime import UTC, date, datetime

from src.chat.service import DefaultChatService
from src.models.domain import (
    Activity,
    AthleteSummary,
    MetricTrend,
    PeriodMetrics,
    Recommendation,
    RecommendationContext,
)


def _activity(**overrides: object) -> Activity:
    defaults = dict(
        id=1,
        athlete_id=42,
        name="Corrida",
        sport_type="Run",
        distance_km=10.0,
        moving_time_s=3000,
        elapsed_time_s=3100,
        total_elevation_gain_m=50.0,
        start_date=datetime(2026, 7, 20, 8, 0, tzinfo=UTC),
        average_speed_kmh=12.0,
        max_speed_kmh=15.0,
    )
    return Activity(**{**defaults, **overrides})


def _metrics(**overrides: object) -> PeriodMetrics:
    defaults = dict(
        period_start=date(2026, 7, 13),
        period_end=date(2026, 7, 19),
        total_distance_km=42.0,
        runs_count=5,
        average_pace="5:18",
        max_pace="6:00",
        min_pace="4:50",
        total_moving_time_s=12000,
        average_moving_time_s=2400,
        total_elevation_gain_m=200.0,
        longest_run_km=18.0,
        fastest_run_pace="4:50",
        most_active_weekday="Saturday",
        consistency_score=0.8,
    )
    return PeriodMetrics(**{**defaults, **overrides})


class _FakeActivityRepository:
    def __init__(self, current: list[Activity], previous: list[Activity]) -> None:
        self._current = current
        self._previous = previous
        self.calls: list[tuple] = []

    def save(self, activity: Activity) -> None:
        raise NotImplementedError

    def get_by_id(self, activity_id: int) -> Activity | None:
        raise NotImplementedError

    def list_by_period(self, athlete_id: int, start: date, end: date) -> list[Activity]:
        self.calls.append((athlete_id, start, end))
        return self._current if len(self.calls) == 1 else self._previous

    def list_all(self, athlete_id: int) -> list[Activity]:
        raise NotImplementedError


class _FakeAnalyticsService:
    def __init__(
        self, current_metrics: PeriodMetrics, previous_metrics: PeriodMetrics | None
    ) -> None:
        self._current_metrics = current_metrics
        self._previous_metrics = previous_metrics
        self.summarize_calls: list[list[Activity]] = []

    def summarize_period(self, activities: list[Activity]) -> PeriodMetrics:
        self.summarize_calls.append(activities)
        if len(self.summarize_calls) == 1:
            return self._current_metrics
        return self._previous_metrics

    def personal_records(self, activities: list[Activity]):
        raise NotImplementedError

    def evolution(self, current: PeriodMetrics, previous: PeriodMetrics) -> list[MetricTrend]:
        return [
            MetricTrend(
                metric="pace_seconds_per_km",
                current_value=300.0,
                previous_value=330.0,
                change_pct=-9.1,
                direction="down",
            )
        ]

    def fatigue_score(self, current: PeriodMetrics, previous: PeriodMetrics | None) -> float:
        return 71.0


class _FakeRecommendationEngine:
    def __init__(self, recommendations: list[Recommendation]) -> None:
        self._recommendations = recommendations
        self.received_context: RecommendationContext | None = None

    def evaluate_all(self, context: RecommendationContext) -> list[Recommendation]:
        self.received_context = context
        return self._recommendations


class _FakeLLMProvider:
    def __init__(self, response: str) -> None:
        self._response = response
        self.received: tuple | None = None

    def generate(self, system_prompt: str, user_message: str, summary: AthleteSummary) -> str:
        self.received = (system_prompt, user_message, summary)
        return self._response


def test_ask_builds_summary_and_returns_llm_response() -> None:
    current_metrics = _metrics(
        total_distance_km=42.0, runs_count=5, average_pace="5:18", longest_run_km=18.0
    )
    previous_metrics = _metrics(total_distance_km=35.0)
    recommendation = Recommendation(
        code="REST", label="Rest tomorrow", severity="medium", context={}
    )

    activity_repo = _FakeActivityRepository(current=[_activity()], previous=[_activity(id=2)])
    analytics = _FakeAnalyticsService(current_metrics, previous_metrics)
    recommendation_engine = _FakeRecommendationEngine([recommendation])
    llm = _FakeLLMProvider("Sua semana foi ótima!")

    service = DefaultChatService(activity_repo, analytics, recommendation_engine, llm)

    answer = service.ask(athlete_id=42, question="Como foi minha semana?")

    assert answer == "Sua semana foi ótima!"
    system_prompt, user_message, summary = llm.received
    assert "Nexa" in system_prompt
    assert user_message == "Como foi minha semana?"
    assert summary.period_distance_km == 42.0
    assert summary.period_runs == 5
    assert summary.average_pace == "5:18"
    assert summary.longest_run_km == 18.0
    assert summary.fatigue_score == 71.0
    assert summary.recommendations == [recommendation]


def test_ask_passes_trends_and_activities_to_recommendation_engine() -> None:
    current_metrics = _metrics()
    previous_metrics = _metrics(total_distance_km=35.0)
    current_activities = [_activity()]

    activity_repo = _FakeActivityRepository(
        current=current_activities, previous=[_activity(id=2)]
    )
    analytics = _FakeAnalyticsService(current_metrics, previous_metrics)
    recommendation_engine = _FakeRecommendationEngine([])
    llm = _FakeLLMProvider("ok")

    service = DefaultChatService(activity_repo, analytics, recommendation_engine, llm)
    service.ask(athlete_id=42, question="oi")

    context = recommendation_engine.received_context
    assert context.current == current_metrics
    assert context.previous == previous_metrics
    assert context.activities == current_activities
    assert len(context.trends) == 1


def test_ask_handles_missing_previous_period_gracefully() -> None:
    current_metrics = _metrics()

    activity_repo = _FakeActivityRepository(current=[_activity()], previous=[])
    analytics = _FakeAnalyticsService(current_metrics, previous_metrics=None)
    recommendation_engine = _FakeRecommendationEngine([])
    llm = _FakeLLMProvider("ok")

    service = DefaultChatService(activity_repo, analytics, recommendation_engine, llm)
    service.ask(athlete_id=42, question="oi")

    context = recommendation_engine.received_context
    assert context.previous is None
    assert context.trends == []


def test_build_summary_never_touches_the_llm_provider() -> None:
    current_metrics = _metrics(total_distance_km=42.0)
    activity_repo = _FakeActivityRepository(current=[_activity()], previous=[])
    analytics = _FakeAnalyticsService(current_metrics, previous_metrics=None)
    recommendation_engine = _FakeRecommendationEngine([])
    llm = _FakeLLMProvider("should not be called")

    service = DefaultChatService(activity_repo, analytics, recommendation_engine, llm)
    summary = service.build_summary(athlete_id=42)

    assert summary.period_distance_km == 42.0
    assert llm.received is None
