from datetime import UTC, datetime
from unittest.mock import patch

import httpx

from src.auth.models import AthleteCredentials
from src.mcp.strava_client import StravaClient
from src.models.domain import Activity


class _FakeTokenProvider:
    def get_valid_access_token(self, athlete_id: int) -> str:
        return "fake-token"

    def handle_oauth_callback(self, code: str, state: str) -> AthleteCredentials:
        raise NotImplementedError

    def refresh_if_needed(self, credentials: AthleteCredentials) -> AthleteCredentials:
        raise NotImplementedError


def _activity_payload(**overrides: object) -> dict:
    payload = {
        "id": 123,
        "name": "Corrida matinal",
        "sport_type": "Run",
        "distance": 10000.0,
        "moving_time": 3000,
        "elapsed_time": 3100,
        "total_elevation_gain": 120.0,
        "start_date": "2026-07-20T10:00:00Z",
        "average_speed": 3.33,
        "max_speed": 4.5,
    }
    payload.update(overrides)
    return payload


def _response(json_body: object, url: str = "https://www.strava.com/api/v3/x") -> httpx.Response:
    return httpx.Response(200, json=json_body, request=httpx.Request("GET", url))


def test_get_activities_maps_payload_to_domain_model() -> None:
    client = StravaClient(_FakeTokenProvider())

    with patch(
        "src.mcp.strava_client.httpx.get", return_value=_response([_activity_payload()])
    ) as mock_get:
        activities = client.get_activities(athlete_id=1, page=2, per_page=10)

    assert mock_get.call_args.kwargs["headers"] == {"Authorization": "Bearer fake-token"}
    assert mock_get.call_args.kwargs["params"] == {"page": 2, "per_page": 10}
    assert activities == [
        Activity(
            id=123,
            athlete_id=1,
            name="Corrida matinal",
            sport_type="Run",
            distance_km=10.0,
            moving_time_s=3000,
            elapsed_time_s=3100,
            total_elevation_gain_m=120.0,
            start_date=datetime(2026, 7, 20, 10, 0, 0, tzinfo=UTC),
            average_speed_kmh=11.99,
            max_speed_kmh=16.2,
        )
    ]


def test_get_last_activity_returns_none_when_empty() -> None:
    client = StravaClient(_FakeTokenProvider())

    with patch("src.mcp.strava_client.httpx.get", return_value=_response([])):
        assert client.get_last_activity(athlete_id=1) is None


def test_get_activity_stream_coerces_non_numeric_points_to_nan() -> None:
    client = StravaClient(_FakeTokenProvider())
    payload = {
        "heartrate": {"data": [120, 130, 140]},
        "latlng": {"data": [[1.0, 2.0], [1.1, 2.1]]},
    }

    with patch("src.mcp.strava_client.httpx.get", return_value=_response(payload)):
        streams = client.get_activity_stream(
            athlete_id=1, activity_id=5, keys=["heartrate", "latlng"]
        )

    heartrate_stream = next(s for s in streams if s.type == "heartrate")
    latlng_stream = next(s for s in streams if s.type == "latlng")
    assert heartrate_stream.data == [120.0, 130.0, 140.0]
    assert all(value != value for value in latlng_stream.data)


def test_get_week_activities_passes_after_and_per_page_params() -> None:
    client = StravaClient(_FakeTokenProvider())

    with patch("src.mcp.strava_client.httpx.get", return_value=_response([])) as mock_get:
        client.get_week_activities(athlete_id=1)

    params = mock_get.call_args.kwargs["params"]
    assert isinstance(params["after"], int)
    assert params["per_page"] == 200


def test_get_personal_records_maps_stats_payload() -> None:
    client = StravaClient(_FakeTokenProvider())
    stats_payload = {
        "recent_run_totals": {
            "count": 5,
            "distance": 50000,
            "moving_time": 15000,
            "elevation_gain": 300,
        },
        "ytd_run_totals": {
            "count": 40,
            "distance": 400000,
            "moving_time": 120000,
            "elevation_gain": 2000,
        },
        "all_run_totals": {
            "count": 200,
            "distance": 2000000,
            "moving_time": 600000,
            "elevation_gain": 10000,
        },
        "biggest_ride_distance": 50000.0,
        "biggest_climb_elevation_gain": 500.0,
    }

    with patch("src.mcp.strava_client.httpx.get", return_value=_response(stats_payload)):
        records = client.get_personal_records(athlete_id=1)

    assert records.all_run_totals.distance_km == 2000.0
    assert records.biggest_ride_distance_km == 50.0
    assert records.biggest_climb_elevation_gain_m == 500.0
