"""Cliente HTTP concreto que fala com a API real do Strava.

Satisfaz o Protocol `src.mcp.interfaces.StravaDataSource`. Só busca e normaliza
dados — nenhum cálculo de métrica acontece aqui (isso é do Analytics Engine).
"""

from datetime import UTC, datetime, timedelta

import httpx

from src.auth.interfaces import TokenProvider
from src.models.domain import Activity, AthleteStats, Stream, TotalsSnapshot

_BASE_URL = "https://www.strava.com/api/v3"


class StravaClient:
    def __init__(self, token_provider: TokenProvider, timeout: float = 15.0) -> None:
        self._token_provider = token_provider
        self._timeout = timeout

    def get_last_activity(self, athlete_id: int) -> Activity | None:
        activities = self.get_activities(athlete_id, page=1, per_page=1)
        return activities[0] if activities else None

    def get_activities(
        self, athlete_id: int, page: int = 1, per_page: int = 30
    ) -> list[Activity]:
        payload = self._get(
            athlete_id, "/athlete/activities", params={"page": page, "per_page": per_page}
        )
        return [_activity_from_payload(item, athlete_id) for item in payload]

    def get_activity(self, athlete_id: int, activity_id: int) -> Activity:
        payload = self._get(athlete_id, f"/activities/{activity_id}")
        return _activity_from_payload(payload, athlete_id)

    def get_activity_stream(
        self, athlete_id: int, activity_id: int, keys: list[str]
    ) -> list[Stream]:
        payload = self._get(
            athlete_id,
            f"/activities/{activity_id}/streams",
            params={"keys": ",".join(keys), "key_by_type": "true"},
        )
        return [
            Stream(activity_id=activity_id, type=stream_type, data=_as_float_list(stream["data"]))
            for stream_type, stream in payload.items()
        ]

    def get_week_activities(self, athlete_id: int) -> list[Activity]:
        return self._activities_since(athlete_id, self._start_of_week())

    def get_month_activities(self, athlete_id: int) -> list[Activity]:
        return self._activities_since(athlete_id, self._start_of_month())

    def get_personal_records(self, athlete_id: int) -> AthleteStats:
        payload = self._get(athlete_id, f"/athletes/{athlete_id}/stats")
        return AthleteStats(
            recent_run_totals=_totals_from_payload(payload["recent_run_totals"]),
            ytd_run_totals=_totals_from_payload(payload["ytd_run_totals"]),
            all_run_totals=_totals_from_payload(payload["all_run_totals"]),
            biggest_ride_distance_km=_meters_to_km(payload.get("biggest_ride_distance")),
            biggest_climb_elevation_gain_m=payload.get("biggest_climb_elevation_gain"),
        )

    def _activities_since(self, athlete_id: int, since: datetime) -> list[Activity]:
        payload = self._get(
            athlete_id,
            "/athlete/activities",
            params={"after": int(since.timestamp()), "per_page": 200},
        )
        return [_activity_from_payload(item, athlete_id) for item in payload]

    def _get(self, athlete_id: int, path: str, params: dict | None = None) -> dict | list:
        token = self._token_provider.get_valid_access_token(athlete_id)
        response = httpx.get(
            f"{_BASE_URL}{path}",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=self._timeout,
        )
        response.raise_for_status()
        return response.json()

    @staticmethod
    def _start_of_week() -> datetime:
        now = datetime.now(UTC)
        return (now - timedelta(days=now.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    @staticmethod
    def _start_of_month() -> datetime:
        return datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _activity_from_payload(payload: dict, athlete_id: int) -> Activity:
    return Activity(
        id=payload["id"],
        athlete_id=athlete_id,
        name=payload["name"],
        sport_type=payload.get("sport_type", payload.get("type", "Unknown")),
        distance_km=_meters_to_km(payload["distance"]),
        moving_time_s=payload["moving_time"],
        elapsed_time_s=payload["elapsed_time"],
        total_elevation_gain_m=payload["total_elevation_gain"],
        start_date=datetime.fromisoformat(payload["start_date"].replace("Z", "+00:00")),
        average_speed_kmh=_mps_to_kmh(payload["average_speed"]),
        max_speed_kmh=_mps_to_kmh(payload.get("max_speed", 0.0)),
    )


def _totals_from_payload(payload: dict) -> TotalsSnapshot:
    return TotalsSnapshot(
        count=payload["count"],
        distance_km=_meters_to_km(payload["distance"]),
        moving_time_s=payload["moving_time"],
        elevation_gain_m=payload["elevation_gain"],
    )


def _as_float_list(data: list) -> list[float]:
    return [float(value) if isinstance(value, (int, float)) else float("nan") for value in data]


def _meters_to_km(meters: float | None) -> float:
    return round(meters / 1000, 3) if meters is not None else 0.0


def _mps_to_kmh(mps: float) -> float:
    return round(mps * 3.6, 2)
