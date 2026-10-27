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


_FIT_EPOCH_UNIX_S = 631065600
_GARMIN_ZONE_BOUNDARIES = [100, 119, 139, 159, 179, 199]


def fit_run_bytes(
    start: datetime = datetime(2026, 10, 1, 9, 0, tzinfo=UTC),
    segments_s: tuple[int, ...] = (60, 60),
    pause_s: int = 30,
    heart_rates: tuple[int, ...] = (150, 179),
    speed_ms: float = 3.0,
    serial_number: int = 1234,
    utc_offset_s: int = -10800,
    max_hr: int = 199,
    zone_boundaries: list[int] | None = None,
    session_distance_m: float | None = None,
) -> bytes:
    """Corrida sintética "realista": 1 ponto/s, pausas entre trechos, fuso, cadência e zonas.

    A FC alterna entre `heart_rates` a cada ponto. O tempo em zona do "relógio" é calculado
    aqui com a convenção do Garmin (limite pertence à zona de cima), como num arquivo real.
    `session_distance_m` permite gravar um total inconsistente para testar a conciliação.
    """
    boundaries = zone_boundaries or _GARMIN_ZONE_BOUNDARIES
    encoder = Encoder()
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["FILE_ID"],
            "type": "activity",
            "manufacturer": "garmin",
            "product": 1,
            "serial_number": serial_number,
            "time_created": start,
        }
    )

    seconds_in_zone = [0.0] * 7
    moment, distance, point = start, 0.0, 0
    for segment_index, segment_s in enumerate(segments_s):
        if segment_index:
            moment += timedelta(seconds=pause_s)
        encoder.write_mesg(
            {"mesg_num": _MESG_NUM["EVENT"], "timestamp": moment, "event": "timer",
             "event_type": "start"}
        )
        for _ in range(segment_s):
            heart_rate = heart_rates[point % len(heart_rates)]
            seconds_in_zone[sum(1 for b in boundaries if b <= heart_rate)] += 1
            encoder.write_mesg(
                {
                    "mesg_num": _MESG_NUM["RECORD"],
                    "timestamp": moment,
                    "heart_rate": heart_rate,
                    "distance": distance,
                    "enhanced_speed": speed_ms,
                    "cadence": 80,
                    "fractional_cadence": 0.5,
                }
            )
            moment += timedelta(seconds=1)
            distance += speed_ms
            point += 1
        encoder.write_mesg(
            {"mesg_num": _MESG_NUM["EVENT"], "timestamp": moment, "event": "timer",
             "event_type": "stop_all"}
        )

    moving_s = float(sum(segments_s))
    elapsed_s = moving_s + pause_s * (len(segments_s) - 1)
    total_distance = session_distance_m if session_distance_m is not None else distance - speed_ms
    totals = {
        "timestamp": moment,
        "start_time": start,
        "total_elapsed_time": elapsed_s,
        "total_timer_time": moving_s,
        "total_distance": total_distance,
        "enhanced_avg_speed": speed_ms,
        "avg_heart_rate": round(sum(heart_rates) / len(heart_rates)),
        "avg_cadence": 80,
        "avg_fractional_cadence": 0.5,
    }
    encoder.write_mesg(
        {"mesg_num": _MESG_NUM["LAP"], "message_index": 0, "intensity": "active", **totals}
    )
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["TIME_IN_ZONE"],
            "timestamp": moment,
            "reference_mesg": "session",
            "reference_index": 0,
            "time_in_hr_zone": seconds_in_zone,
            "hr_zone_high_boundary": boundaries,
            "hr_calc_type": "percent_max_hr",
            "max_heart_rate": max_hr,
            "resting_heart_rate": 61,
        }
    )
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["SESSION"],
            "message_index": 0,
            "sport": "running",
            "sub_sport": "generic",
            "num_laps": 1,
            **totals,
        }
    )
    encoder.write_mesg(
        {
            "mesg_num": _MESG_NUM["ACTIVITY"],
            "timestamp": moment,
            "local_timestamp": int(moment.timestamp()) - _FIT_EPOCH_UNIX_S + utc_offset_s,
            "num_sessions": 1,
            "type": "manual",
            "event": "activity",
            "event_type": "stop",
        }
    )
    return encoder.close()
