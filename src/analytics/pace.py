"""Formatação de pace ("mm:ss" por km) — compartilhado entre calculators e service."""


def format_pace(seconds_per_km: float) -> str:
    minutes, seconds = divmod(round(seconds_per_km), 60)
    return f"{minutes}:{seconds:02d}"


def pace_to_seconds(pace: str) -> float:
    minutes, seconds = pace.split(":")
    return int(minutes) * 60 + int(seconds)
