"""Modelos de domínio compartilhados entre camadas — o "idioma comum" do sistema.

Ver docs/architecture.md. Nenhuma lógica aqui, só estrutura de dados. Os números já vêm
calculados da gold (dbt); estes modelos só os transportam até a Nexa, a API e o MCP.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

Severity = Literal["low", "medium", "high"]


class Exercise(BaseModel):
    """Exercício do catálogo (`gold.dim_exercise`), só os aprovados pela revisão."""

    exercise_id: str
    name: str
    category: str
    target: str
    prescription: str
    how_to: str


class Recommendation(BaseModel):
    """Uma regra que disparou numa semana (`gold.fct_recommendation`).

    `observed_value` é o número que disparou a regra; `reference_value`, aquele com que foi
    comparado (quando a regra compara). `unit` vale para os dois e para `threshold_value`.
    """

    week_start: date
    code: str
    label: str
    severity: Severity
    observed_value: float | None
    threshold_value: float
    reference_value: float | None
    unit: str
    exercises: list[Exercise] = []


class WeekSummary(BaseModel):
    """Uma semana (segunda a domingo) de `gold.fct_weekly_load`."""

    week_start: date
    is_complete_week: bool
    runs: int
    run_distance_km: float
    moving_time_min: float
    run_pace: str | None
    run_distance_change_pct: float | None
    high_intensity_min: float
    high_intensity_share_pct: float | None
    longest_streak_days: int


class ActivitySummary(BaseModel):
    """Uma atividade de `gold.fct_activity`."""

    activity_id: str
    start_local: datetime
    sport: str
    distance_km: float | None
    moving_time_s: float | None
    avg_pace: str | None
    avg_hr: float | None
    max_hr: float | None
    avg_cadence_spm: float | None
    ascent_m: float | None


class HrZoneTime(BaseModel):
    """Tempo numa zona de FC de uma atividade (`gold.fct_activity_hr_zone`)."""

    zone_number: int
    zone_label: str
    lower_bpm: int
    upper_bpm: int | None
    seconds: float


class TrainingSummary(BaseModel):
    """Resumo estruturado enviado à AI Layer — o único dado que o LLM enxerga.

    `current_week` é a semana em andamento (`is_complete_week = false` no meio da semana);
    `recommendations` traz as regras disparadas nela e na semana anterior.
    """

    current_week: WeekSummary
    previous_week: WeekSummary | None
    recommendations: list[Recommendation]
    last_activity: ActivitySummary | None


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
