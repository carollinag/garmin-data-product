"""Modelos de domínio compartilhados entre camadas — o "idioma comum" do sistema.

Ver docs/architecture.md. Nenhuma lógica aqui, só estrutura de dados.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class Athlete(BaseModel):
    id: int
    username: str | None = None
    firstname: str | None = None
    lastname: str | None = None


class Activity(BaseModel):
    id: int
    athlete_id: int
    name: str
    sport_type: str
    distance_km: float
    moving_time_s: int
    elapsed_time_s: int
    total_elevation_gain_m: float
    start_date: datetime
    average_speed_kmh: float
    max_speed_kmh: float


class Split(BaseModel):
    activity_id: int
    split_index: int
    distance_km: float
    elapsed_time_s: int
    average_speed_kmh: float
    elevation_difference_m: float


class Stream(BaseModel):
    activity_id: int
    type: str
    data: list[float]


class PeriodMetrics(BaseModel):
    """Saída do Analytics Engine para um período (semana, mês, ano)."""

    period_start: date
    period_end: date
    total_distance_km: float
    runs_count: int
    average_pace: str
    max_pace: str
    min_pace: str
    total_moving_time_s: int
    average_moving_time_s: int
    total_elevation_gain_m: float
    longest_run_km: float
    fastest_run_pace: str
    most_active_weekday: str | None
    consistency_score: float


class PersonalRecords(BaseModel):
    """Recordes calculados pelo Analytics Engine a partir do histórico em cache."""

    longest_run_km: float
    fastest_pace: str
    highest_elevation_gain_m: float
    longest_moving_time_s: int


class TotalsSnapshot(BaseModel):
    count: int
    distance_km: float
    moving_time_s: int
    elevation_gain_m: float


class AthleteStats(BaseModel):
    """Totais nativos do Strava (endpoint /athletes/{id}/stats).

    Distinto de `PersonalRecords`: aqui é o dado bruto que o Strava já
    mantém, sem nenhum cálculo nosso — é o que a tool MCP `get_personal_records`
    expõe. `PersonalRecords` (acima) é o que o Analytics Engine deriva depois,
    a partir do histórico completo salvo na Persistence.
    """

    recent_run_totals: TotalsSnapshot
    ytd_run_totals: TotalsSnapshot
    all_run_totals: TotalsSnapshot
    biggest_ride_distance_km: float | None = None
    biggest_climb_elevation_gain_m: float | None = None


class MetricTrend(BaseModel):
    """Comparação de uma métrica entre dois períodos — "evolução do pace/distância".

    `direction` é puramente descritivo (o número subiu, caiu ou ficou igual);
    julgar se isso é bom ou ruim é responsabilidade do Recommendation Engine.
    """

    metric: str
    current_value: float
    previous_value: float
    change_pct: float
    direction: Literal["up", "down", "stable"]


class Recommendation(BaseModel):
    """Saída do Recommendation Engine. `label` é um texto curto já determinístico

    (ex: "Rest tomorrow"), não gerado pelo LLM — o LLM só elabora em cima dele.
    """

    code: str
    label: str
    severity: Literal["low", "medium", "high"]
    context: dict[str, float | int | str]


class RecommendationContext(BaseModel):
    """Entrada do Recommendation Engine — tudo que uma Rule pode enxergar.

    `previous`/`trends` ficam vazios quando não há período anterior disponível
    (ex: primeira semana de uso) — as regras que dependem disso devem lidar
    com isso retornando None.
    """

    current: PeriodMetrics
    previous: PeriodMetrics | None = None
    trends: list[MetricTrend] = []
    activities: list[Activity] = []


class AthleteSummary(BaseModel):
    """Resumo estruturado enviado à AI Layer — o único dado que o LLM enxerga.

    `period_*` porque o período é parametrizável (semana, mês, ...) — ver
    `ChatService.build_summary(athlete_id, period_days=...)`.
    """

    period_distance_km: float
    period_runs: int
    average_pace: str
    longest_run_km: float
    fatigue_score: float
    recommendations: list[Recommendation]


FileKind = Literal["fit", "json", "other"]
FileStatus = Literal["loaded", "ignored", "failed"]


class LandingFile(BaseModel):
    """Um arquivo encontrado na landing, já lido em memória.

    `source_path` é relativo à landing e usa "!" para descer em zips aninhados
    (ex: "export.zip!UploadedFiles_Part1.zip!123.fit"). `sha256` é do conteúdo,
    não do caminho — é a chave de idempotência da ingestão.
    """

    source_path: str
    sha256: str
    kind: FileKind
    content: bytes


class IngestionReport(BaseModel):
    """Resultado de uma execução da ingestão (o que vai para `bronze.ingestion_runs`)."""

    run_id: int
    files_seen: int = 0
    files_loaded: int = 0
    files_skipped: int = 0
    files_ignored: int = 0
    files_failed: int = 0
    rows_loaded: int = 0
