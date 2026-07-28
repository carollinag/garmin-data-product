"""Tabelas SQLAlchemy. Mapeiam 1:1 (quando possível) para os modelos de domínio
em src/models/domain.py — a conversão fica nos repositórios, não aqui.
"""

from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base


class AthleteORM(Base):
    __tablename__ = "athletes"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str | None]
    firstname: Mapped[str | None]
    lastname: Mapped[str | None]


class ActivityORM(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    athlete_id: Mapped[int] = mapped_column(ForeignKey("athletes.id"), index=True)
    name: Mapped[str]
    sport_type: Mapped[str]
    distance_km: Mapped[float]
    moving_time_s: Mapped[int]
    elapsed_time_s: Mapped[int]
    total_elevation_gain_m: Mapped[float]
    start_date: Mapped[datetime] = mapped_column(index=True)
    average_speed_kmh: Mapped[float]
    max_speed_kmh: Mapped[float]


class SplitORM(Base):
    __tablename__ = "splits"
    __table_args__ = (UniqueConstraint("activity_id", "split_index"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)
    split_index: Mapped[int]
    distance_km: Mapped[float]
    elapsed_time_s: Mapped[int]
    average_speed_kmh: Mapped[float]
    elevation_difference_m: Mapped[float]


class StreamORM(Base):
    __tablename__ = "streams"
    __table_args__ = (UniqueConstraint("activity_id", "type"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)
    type: Mapped[str]
    data: Mapped[list[float]] = mapped_column(JSON)


class PeriodMetricsORM(Base):
    """Cache de resumos de período já calculados (a "Activity Summary" do spec

    original) — evita recalcular Analytics para o mesmo período repetidamente.
    """

    __tablename__ = "activity_summaries"
    __table_args__ = (UniqueConstraint("athlete_id", "period_type", "period_start", "period_end"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    athlete_id: Mapped[int] = mapped_column(index=True)
    period_type: Mapped[str]
    period_start: Mapped[date]
    period_end: Mapped[date]
    metrics: Mapped[dict] = mapped_column(JSON)
    calculated_at: Mapped[datetime]
