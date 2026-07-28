"""Implementações concretas dos repositórios (SQLAlchemy). Satisfazem os
Protocols de src/database/interfaces.py — camadas acima nunca importam daqui
diretamente, só das interfaces.
"""

from datetime import UTC, date, datetime, time

from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from src.database.base import build_session_factory, session_scope
from src.database.orm import ActivityORM, AthleteORM, PeriodMetricsORM, SplitORM, StreamORM
from src.models.domain import Activity, Athlete, PeriodMetrics, Split, Stream


class SqlAlchemyActivityRepository:
    def __init__(self, session_factory: sessionmaker | None = None) -> None:
        self._session_factory = session_factory or build_session_factory()

    def save(self, activity: Activity) -> None:
        with session_scope(self._session_factory) as session:
            session.merge(ActivityORM(**_activity_to_orm_kwargs(activity)))

    def get_by_id(self, activity_id: int) -> Activity | None:
        with session_scope(self._session_factory) as session:
            row = session.get(ActivityORM, activity_id)
            return _activity_from_orm(row) if row else None

    def list_by_period(self, athlete_id: int, start: date, end: date) -> list[Activity]:
        start_dt = datetime.combine(start, time.min)
        end_dt = datetime.combine(end, time.max)
        with session_scope(self._session_factory) as session:
            stmt = (
                select(ActivityORM)
                .where(
                    ActivityORM.athlete_id == athlete_id,
                    ActivityORM.start_date >= start_dt,
                    ActivityORM.start_date <= end_dt,
                )
                .order_by(ActivityORM.start_date)
            )
            return [_activity_from_orm(row) for row in session.scalars(stmt).all()]

    def list_all(self, athlete_id: int) -> list[Activity]:
        with session_scope(self._session_factory) as session:
            stmt = (
                select(ActivityORM)
                .where(ActivityORM.athlete_id == athlete_id)
                .order_by(ActivityORM.start_date)
            )
            return [_activity_from_orm(row) for row in session.scalars(stmt).all()]


class SqlAlchemyAthleteRepository:
    def __init__(self, session_factory: sessionmaker | None = None) -> None:
        self._session_factory = session_factory or build_session_factory()

    def save(self, athlete: Athlete) -> None:
        with session_scope(self._session_factory) as session:
            session.merge(AthleteORM(**athlete.model_dump()))

    def get_by_id(self, athlete_id: int) -> Athlete | None:
        with session_scope(self._session_factory) as session:
            row = session.get(AthleteORM, athlete_id)
            return Athlete.model_validate(row, from_attributes=True) if row else None


class SqlAlchemySplitRepository:
    def __init__(self, session_factory: sessionmaker | None = None) -> None:
        self._session_factory = session_factory or build_session_factory()

    def save_many(self, splits: list[Split]) -> None:
        if not splits:
            return
        activity_id = splits[0].activity_id
        with session_scope(self._session_factory) as session:
            session.execute(delete(SplitORM).where(SplitORM.activity_id == activity_id))
            session.add_all(SplitORM(**split.model_dump()) for split in splits)

    def list_by_activity(self, activity_id: int) -> list[Split]:
        with session_scope(self._session_factory) as session:
            stmt = (
                select(SplitORM)
                .where(SplitORM.activity_id == activity_id)
                .order_by(SplitORM.split_index)
            )
            rows = session.scalars(stmt).all()
            return [Split.model_validate(row, from_attributes=True) for row in rows]


class SqlAlchemyStreamRepository:
    def __init__(self, session_factory: sessionmaker | None = None) -> None:
        self._session_factory = session_factory or build_session_factory()

    def save_many(self, streams: list[Stream]) -> None:
        if not streams:
            return
        activity_id = streams[0].activity_id
        with session_scope(self._session_factory) as session:
            session.execute(delete(StreamORM).where(StreamORM.activity_id == activity_id))
            session.add_all(StreamORM(**stream.model_dump()) for stream in streams)

    def list_by_activity(self, activity_id: int) -> list[Stream]:
        with session_scope(self._session_factory) as session:
            stmt = select(StreamORM).where(StreamORM.activity_id == activity_id)
            rows = session.scalars(stmt).all()
            return [Stream.model_validate(row, from_attributes=True) for row in rows]


class SqlAlchemyPeriodMetricsRepository:
    def __init__(self, session_factory: sessionmaker | None = None) -> None:
        self._session_factory = session_factory or build_session_factory()

    def save(self, athlete_id: int, period_type: str, metrics: PeriodMetrics) -> None:
        with session_scope(self._session_factory) as session:
            stmt = select(PeriodMetricsORM).where(
                PeriodMetricsORM.athlete_id == athlete_id,
                PeriodMetricsORM.period_type == period_type,
                PeriodMetricsORM.period_start == metrics.period_start,
                PeriodMetricsORM.period_end == metrics.period_end,
            )
            existing = session.scalars(stmt).first()
            payload = metrics.model_dump(mode="json")

            if existing:
                existing.metrics = payload
                existing.calculated_at = datetime.now(UTC).replace(tzinfo=None)
            else:
                session.add(
                    PeriodMetricsORM(
                        athlete_id=athlete_id,
                        period_type=period_type,
                        period_start=metrics.period_start,
                        period_end=metrics.period_end,
                        metrics=payload,
                        calculated_at=datetime.now(UTC).replace(tzinfo=None),
                    )
                )

    def get(
        self, athlete_id: int, period_type: str, start: date, end: date
    ) -> PeriodMetrics | None:
        with session_scope(self._session_factory) as session:
            stmt = select(PeriodMetricsORM).where(
                PeriodMetricsORM.athlete_id == athlete_id,
                PeriodMetricsORM.period_type == period_type,
                PeriodMetricsORM.period_start == start,
                PeriodMetricsORM.period_end == end,
            )
            row = session.scalars(stmt).first()
            return PeriodMetrics.model_validate(row.metrics) if row else None


def _activity_to_orm_kwargs(activity: Activity) -> dict:
    data = activity.model_dump()
    data["start_date"] = activity.start_date.astimezone(UTC).replace(tzinfo=None)
    return data


def _activity_from_orm(row: ActivityORM) -> Activity:
    data = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    data["start_date"] = data["start_date"].replace(tzinfo=UTC)
    return Activity.model_validate(data)
