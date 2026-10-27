"""Gera arquivos FIT sintéticos com o Encoder do SDK oficial — nenhum dado real nos testes."""

from datetime import UTC, datetime, timedelta

from garmin_fit_sdk import Encoder, Profile

_MESG_NUM = Profile["mesg_num"]


def fit_activity_bytes(
    start: datetime = datetime(2026, 10, 1, 9, 0, tzinfo=UTC),
    records: int = 3,
    heart_rate: int = 140,
) -> bytes:
    encoder = Encoder()
    end = start + timedelta(seconds=records - 1)
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["FILE_ID"],
            "type": "activity",
            "manufacturer": "garmin",
            "product": 1,
            "serial_number": 1234,
            "time_created": start,
        }
    )
    for second in range(records):
        encoder.write_mesg(
            {
                "mesg_num": _MESG_NUM["RECORD"],
                "timestamp": start + timedelta(seconds=second),
                "heart_rate": heart_rate,
                "distance": second * 3.0,
                "speed": 3.0,
            }
        )
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["LAP"],
            "timestamp": end,
            "start_time": start,
            "total_elapsed_time": float(records - 1),
            "total_distance": (records - 1) * 3.0,
        }
    )
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["SESSION"],
            "timestamp": end,
            "start_time": start,
            "sport": "running",
            "total_elapsed_time": float(records - 1),
            "total_timer_time": float(records - 1),
            "total_distance": (records - 1) * 3.0,
            "avg_heart_rate": heart_rate,
        }
    )
    return encoder.close()
