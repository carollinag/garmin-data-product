import json

import pytest

from src.ingestion.fit_parser import GarminFitParser
from src.ingestion.interfaces import FitParseError
from tests.ingestion.factories import fit_activity_bytes


def test_parse_returns_messages_by_type_without_mesgs_suffix() -> None:
    messages = GarminFitParser().parse(fit_activity_bytes(records=3))

    assert set(messages) == {"file_id", "record", "lap", "session"}
    assert len(messages["record"]) == 3
    assert messages["session"][0]["sport"] == "running"


def test_parse_returns_json_safe_values() -> None:
    messages = GarminFitParser().parse(fit_activity_bytes())

    assert messages["record"][0]["timestamp"] == "2026-10-01T09:00:00+00:00"
    json.dumps(messages)


def test_parse_keeps_raw_units() -> None:
    messages = GarminFitParser().parse(fit_activity_bytes(records=2))

    assert messages["record"][1]["speed"] == 3.0
    assert messages["record"][1]["distance"] == 3.0


@pytest.mark.parametrize("content", [b"", b"not a fit file at all"])
def test_parse_rejects_invalid_content(content: bytes) -> None:
    with pytest.raises(FitParseError):
        GarminFitParser().parse(content)


def test_parse_rejects_truncated_file() -> None:
    content = fit_activity_bytes(records=50)

    with pytest.raises(FitParseError):
        GarminFitParser().parse(content[: len(content) // 2])
