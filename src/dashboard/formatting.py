"""Formatação para exibição (pt-BR). Só apresenta; os números vêm prontos da gold."""

import pandas as pd

SPORT_LABELS = {
    "running": "Corrida",
    "walking": "Caminhada",
    "cycling": "Ciclismo",
    "hiking": "Trilha",
    "swimming": "Natação",
    "training": "Treino",
}


def is_missing(value) -> bool:
    """None, NaN, NaT e pd.NA (o DuckDB devolve inteiros nulos como pd.NA)."""
    return value is None or bool(pd.isna(value))


def sport_label(sport: str | None) -> str:
    if is_missing(sport):
        return "—"
    return SPORT_LABELS.get(sport, sport.replace("_", " ").capitalize())


def number(value, decimals: int = 1, suffix: str = "") -> str:
    if is_missing(value):
        return "—"
    text = f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text}{suffix}"


def duration(seconds) -> str:
    """3725 → '1:02:05'; 330 → '5:30'."""
    if is_missing(seconds):
        return "—"
    total = round(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def pace(minutes_per_km) -> str:
    """5.5 → '5:30 /km'."""
    if is_missing(minutes_per_km):
        return "—"
    return f"{duration(minutes_per_km * 60)} /km"
