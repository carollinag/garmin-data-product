"""Contrato da camada de Ingestion: ler arquivos brutos da landing e decodificá-los.

Nada aqui interpreta o dado (unidade, fuso, regra de negócio) — isso é trabalho
da silver, no dbt. A ingestão só garante que o arquivo chegou inteiro e legível.
"""

from collections.abc import Iterator
from typing import Any, Protocol

from src.models.domain import LandingFile

FitMessages = dict[str, list[dict[str, Any]]]


class FitParseError(Exception):
    pass


class LandingSource(Protocol):
    def list_files(self) -> Iterator[LandingFile]: ...


class FitParser(Protocol):
    def parse(self, content: bytes) -> FitMessages: ...
