"""Lê a pasta landing, descendo em zips (o export do Garmin traz zip dentro de zip)."""

import hashlib
import io
import zipfile
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from src.models.domain import FileKind, LandingFile

_NESTED_SEPARATOR = "!"
_JUNK_PREFIXES = ("__MACOSX/", "._")
_JUNK_NAMES = {".DS_Store", "Thumbs.db"}


class LocalLandingSource:
    def __init__(self, landing_dir: str | Path) -> None:
        self._landing_dir = Path(landing_dir)

    def list_files(self) -> Iterator[LandingFile]:
        if not self._landing_dir.exists():
            return
        for path in sorted(p for p in self._landing_dir.rglob("*") if p.is_file()):
            relative = path.relative_to(self._landing_dir).as_posix()
            if _is_junk(relative):
                continue
            yield from _expand(relative, path.read_bytes())


def _expand(source_path: str, content: bytes) -> Iterator[LandingFile]:
    if source_path.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for member in sorted(archive.namelist()):
                if member.endswith("/") or _is_junk(member):
                    continue
                nested_path = f"{source_path}{_NESTED_SEPARATOR}{member}"
                yield from _expand(nested_path, archive.read(member))
        return

    yield LandingFile(
        source_path=source_path,
        sha256=hashlib.sha256(content).hexdigest(),
        kind=_kind_of(source_path),
        content=content,
    )


def _kind_of(source_path: str) -> FileKind:
    suffix = PurePosixPath(source_path.rsplit(_NESTED_SEPARATOR, 1)[-1]).suffix.lower()
    if suffix == ".fit":
        return "fit"
    if suffix == ".json":
        return "json"
    return "other"


def _is_junk(path: str) -> bool:
    name = PurePosixPath(path).name
    return path.startswith(_JUNK_PREFIXES) or name.startswith("._") or name in _JUNK_NAMES
