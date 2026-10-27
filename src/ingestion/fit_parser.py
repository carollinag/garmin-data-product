"""Decodifica FIT com o SDK oficial da Garmin e devolve mensagens JSON-safe.

Mantém os valores como o SDK entrega (posição em semicírculos, velocidade em m/s):
converter unidade é regra de negócio e fica na silver.
"""

import math
from datetime import date, datetime
from enum import Enum
from typing import Any

from garmin_fit_sdk import Decoder, Stream

from src.ingestion.interfaces import FitMessages, FitParseError

_MESGS_SUFFIX = "_mesgs"


class GarminFitParser:
    def parse(self, content: bytes) -> FitMessages:
        if not content:
            raise FitParseError("arquivo vazio")

        decoder = Decoder(Stream.from_byte_array(bytearray(content)))
        if not decoder.is_fit():
            raise FitParseError("não é um arquivo FIT")

        # is_fit() consome o stream; read() precisa de um decoder novo.
        decoder = Decoder(Stream.from_byte_array(bytearray(content)))
        messages, errors = decoder.read()
        if errors:
            raise FitParseError("; ".join(str(error) for error in errors))

        return {
            name.removesuffix(_MESGS_SUFFIX): [_json_safe(message) for message in items]
            for name, items in messages.items()
        }


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, bytes | bytearray):
        return value.hex()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
