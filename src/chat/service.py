"""Orquestra: pergunta do usuário -> Analytics/Recommendations -> LLM -> resposta.

Satisfaz o Protocol ChatService. Nunca fala com MCP/Strava diretamente — só
via Persistence (ActivityRepository), que já deve estar populada por uma
sincronização prévia (services/ vai cuidar disso).
"""

from datetime import UTC, datetime, timedelta

from src.analytics.interfaces import AnalyticsService
from src.database.interfaces import ActivityRepository
from src.llm.interfaces import LLMProvider
from src.llm.prompt_builder import PromptBuilder
from src.models.domain import Activity, AthleteSummary, PeriodMetrics, RecommendationContext
from src.recommendations.interfaces import RecommendationEngine

_PERIOD_DAYS = 7


class DefaultChatService:
    def __init__(
        self,
        activity_repository: ActivityRepository,
        analytics_service: AnalyticsService,
        recommendation_engine: RecommendationEngine,
        llm_provider: LLMProvider,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._activity_repository = activity_repository
        self._analytics_service = analytics_service
        self._recommendation_engine = recommendation_engine
        self._llm_provider = llm_provider
        self._prompt_builder = prompt_builder or PromptBuilder()

    def ask(self, athlete_id: int, question: str, period_days: int = _PERIOD_DAYS) -> str:
        summary = self.build_summary(athlete_id, period_days=period_days)
        return self._llm_provider.generate(self._prompt_builder.system_prompt(), question, summary)

    def build_summary(self, athlete_id: int, period_days: int = _PERIOD_DAYS) -> AthleteSummary:
        """Monta o resumo estruturado sem chamar o LLM — útil para inspecionar

        o que a Nexa receberia, ou para interpretar manualmente sem precisar
        de credenciais de IA configuradas. `period_days` define o tamanho da
        janela "atual" (e da "anterior", usada para comparação) — 7 para
        semana, 30 para mês, etc.
        """
        today = datetime.now(UTC).date()
        current_start = today - timedelta(days=period_days - 1)
        previous_start = current_start - timedelta(days=period_days)
        previous_end = current_start - timedelta(days=1)

        current_activities = self._activity_repository.list_by_period(
            athlete_id, current_start, today
        )
        previous_activities = self._activity_repository.list_by_period(
            athlete_id, previous_start, previous_end
        )

        current_metrics = self._analytics_service.summarize_period(current_activities)
        previous_metrics = self._maybe_summarize(previous_activities)

        trends = (
            self._analytics_service.evolution(current_metrics, previous_metrics)
            if previous_metrics
            else []
        )
        recommendations = self._recommendation_engine.evaluate_all(
            RecommendationContext(
                current=current_metrics,
                previous=previous_metrics,
                trends=trends,
                activities=current_activities,
            )
        )

        return AthleteSummary(
            period_distance_km=current_metrics.total_distance_km,
            period_runs=current_metrics.runs_count,
            average_pace=current_metrics.average_pace,
            longest_run_km=current_metrics.longest_run_km,
            fatigue_score=self._analytics_service.fatigue_score(current_metrics, previous_metrics),
            recommendations=recommendations,
        )

    def _maybe_summarize(self, activities: list[Activity]) -> PeriodMetrics | None:
        return self._analytics_service.summarize_period(activities) if activities else None
