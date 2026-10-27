"""Composition root — o único lugar do sistema que conhece todas as

implementações concretas ao mesmo tempo. Todo o resto do código só depende
de interfaces (ver docs/architecture.md).

Cada peça é um `cached_property`: construir o Container não toca rede nem
credenciais (seguro para import/testes); só o primeiro uso de cada atributo
constrói a implementação real, então "chat_service" só exige uma chave de
LLM válida quando alguém de fato pergunta algo à Nexa.
"""

from functools import cached_property

from src.analytics.interfaces import AnalyticsService
from src.analytics.service import DefaultAnalyticsService
from src.auth.interfaces import TokenProvider
from src.auth.oauth2_manager import OAuth2Manager
from src.chat.interfaces import ChatService
from src.chat.service import DefaultChatService
from src.config.settings import Settings, get_settings
from src.database.base import build_engine, build_session_factory
from src.database.interfaces import ActivityRepository
from src.database.repositories import SqlAlchemyActivityRepository
from src.ingestion.fit_parser import GarminFitParser
from src.ingestion.interfaces import FitParser, LandingSource
from src.ingestion.landing import LocalLandingSource
from src.llm.factory import build_llm_provider
from src.llm.interfaces import LLMProvider
from src.mcp.interfaces import StravaDataSource
from src.mcp.strava_client import StravaClient
from src.recommendations.engine import DefaultRecommendationEngine
from src.recommendations.interfaces import RecommendationEngine
from src.services.ingest_landing import IngestLandingUseCase
from src.services.sync_activities import SyncActivitiesUseCase
from src.warehouse.bronze import DuckDbBronzeStore
from src.warehouse.interfaces import BronzeStore


class Container:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @cached_property
    def token_provider(self) -> TokenProvider:
        return OAuth2Manager(self.settings)

    @cached_property
    def strava_data_source(self) -> StravaDataSource:
        return StravaClient(self.token_provider)

    @cached_property
    def activity_repository(self) -> ActivityRepository:
        engine = build_engine(self.settings.database_url)
        return SqlAlchemyActivityRepository(build_session_factory(engine))

    @cached_property
    def analytics_service(self) -> AnalyticsService:
        return DefaultAnalyticsService()

    @cached_property
    def recommendation_engine(self) -> RecommendationEngine:
        return DefaultRecommendationEngine()

    @cached_property
    def llm_provider(self) -> LLMProvider:
        return build_llm_provider(self.settings)

    @cached_property
    def chat_service(self) -> ChatService:
        return DefaultChatService(
            activity_repository=self.activity_repository,
            analytics_service=self.analytics_service,
            recommendation_engine=self.recommendation_engine,
            llm_provider=self.llm_provider,
        )

    @cached_property
    def sync_activities(self) -> SyncActivitiesUseCase:
        return SyncActivitiesUseCase(
            data_source=self.strava_data_source, activity_repository=self.activity_repository
        )

    @cached_property
    def landing_source(self) -> LandingSource:
        return LocalLandingSource(self.settings.landing_dir)

    @cached_property
    def fit_parser(self) -> FitParser:
        return GarminFitParser()

    @cached_property
    def bronze_store(self) -> BronzeStore:
        return DuckDbBronzeStore(self.settings.warehouse_path)

    @cached_property
    def ingest_landing(self) -> IngestLandingUseCase:
        return IngestLandingUseCase(
            source=self.landing_source,
            fit_parser=self.fit_parser,
            bronze_store=self.bronze_store,
        )


def build_container(settings: Settings | None = None) -> Container:
    return Container(settings or get_settings())
