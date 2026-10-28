"""Composition root do pipeline de dados (landing → bronze), sem nada do app antigo.

Importa só ingestão e warehouse, então roda no ambiente enxuto do pipeline (o mesmo que o
Airflow usa), que não tem fastapi, SDKs de LLM nem MCP. O `Container` do app herda daqui,
então cada peça continua montada em um lugar só.
"""

from functools import cached_property

from src.config.settings import Settings, get_settings
from src.ingestion.fit_parser import GarminFitParser
from src.ingestion.interfaces import FitParser, LandingSource
from src.ingestion.landing import LocalLandingSource
from src.services.ingest_landing import IngestLandingUseCase
from src.warehouse.bronze import DuckDbBronzeStore
from src.warehouse.gold import DuckDbGoldReader
from src.warehouse.interfaces import BronzeStore, GoldReader, TrainingReader
from src.warehouse.training import DuckDbTrainingReader


class PipelineContainer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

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
    def gold_reader(self) -> GoldReader:
        return DuckDbGoldReader(self.settings.warehouse_path)

    @cached_property
    def training_reader(self) -> TrainingReader:
        return DuckDbTrainingReader(self.settings.warehouse_path)

    @cached_property
    def ingest_landing(self) -> IngestLandingUseCase:
        return IngestLandingUseCase(
            source=self.landing_source,
            fit_parser=self.fit_parser,
            bronze_store=self.bronze_store,
        )


def build_pipeline_container(settings: Settings | None = None) -> PipelineContainer:
    return PipelineContainer(settings or get_settings())
