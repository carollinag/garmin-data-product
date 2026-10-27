import hashlib
import io
import zipfile
from pathlib import Path

from src.ingestion.landing import LocalLandingSource


def _zip_bytes(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_lists_loose_files_with_kind_and_content_hash(tmp_path: Path) -> None:
    (tmp_path / "corrida.FIT").write_bytes(b"fit-bytes")
    (tmp_path / "sono.json").write_bytes(b"{}")
    (tmp_path / "leia-me.txt").write_bytes(b"txt")

    files = {f.source_path: f for f in LocalLandingSource(tmp_path).list_files()}

    assert {path: f.kind for path, f in files.items()} == {
        "corrida.FIT": "fit",
        "leia-me.txt": "other",
        "sono.json": "json",
    }
    assert files["corrida.FIT"].sha256 == hashlib.sha256(b"fit-bytes").hexdigest()


def test_descends_into_nested_zips(tmp_path: Path) -> None:
    inner = _zip_bytes({"123.fit": b"fit-bytes"})
    outer = _zip_bytes(
        {
            "DI_CONNECT/UploadedFiles_Part1.zip": inner,
            "DI_CONNECT/wellness/sleep.json": b"[]",
            "DI_CONNECT/": b"",
        }
    )
    (tmp_path / "export.zip").write_bytes(outer)

    paths = [f.source_path for f in LocalLandingSource(tmp_path).list_files()]

    assert paths == [
        "export.zip!DI_CONNECT/UploadedFiles_Part1.zip!123.fit",
        "export.zip!DI_CONNECT/wellness/sleep.json",
    ]


def test_skips_os_junk_files(tmp_path: Path) -> None:
    (tmp_path / ".DS_Store").write_bytes(b"junk")
    (tmp_path / "export.zip").write_bytes(
        _zip_bytes({"__MACOSX/._a.fit": b"junk", "._b.fit": b"junk", "a.fit": b"ok"})
    )

    paths = [f.source_path for f in LocalLandingSource(tmp_path).list_files()]

    assert paths == ["export.zip!a.fit"]


def test_missing_landing_dir_yields_nothing(tmp_path: Path) -> None:
    assert list(LocalLandingSource(tmp_path / "nao-existe").list_files()) == []
