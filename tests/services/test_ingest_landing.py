import hashlib
from collections.abc import Iterator

from src.ingestion.interfaces import FitMessages, FitParseError
from src.models.domain import FileStatus, IngestionReport, LandingFile
from src.services.ingest_landing import IngestLandingUseCase


def _file(path: str, kind: str, content: bytes | None = None) -> LandingFile:
    content = content if content is not None else path.encode()
    return LandingFile(
        source_path=path,
        sha256=hashlib.sha256(content).hexdigest(),
        kind=kind,
        content=content,
    )


class _FakeLandingSource:
    def __init__(self, files: list[LandingFile]) -> None:
        self._files = files

    def list_files(self) -> Iterator[LandingFile]:
        yield from self._files


class _FakeFitParser:
    def parse(self, content: bytes) -> FitMessages:
        if content == b"corrompido":
            raise FitParseError("truncado")
        return {"record": [{"heart_rate": 140}, {"heart_rate": 141}]}


class _FakeBronzeStore:
    def __init__(self, processed: set[str] | None = None) -> None:
        self.processed = processed or set()
        self.statuses: dict[str, tuple[FileStatus, str | None]] = {}
        self.finished: IngestionReport | None = None

    def start_run(self) -> int:
        return 7

    def is_processed(self, sha256: str) -> bool:
        return sha256 in self.processed

    def load_fit(self, run_id: int, file: LandingFile, messages: FitMessages) -> int:
        self._mark(file, "loaded")
        return sum(len(items) for items in messages.values())

    def load_json(self, run_id: int, file: LandingFile) -> int:
        if file.content == b"{nope":
            raise ValueError("Expecting property name")
        self._mark(file, "loaded")
        return 1

    def record_file(
        self, run_id: int, file: LandingFile, status: FileStatus, error: str | None = None
    ) -> None:
        self.statuses[file.source_path] = (status, error)
        if status == "ignored":
            self.processed.add(file.sha256)

    def finish_run(self, report: IngestionReport) -> None:
        self.finished = report

    def _mark(self, file: LandingFile, status: FileStatus) -> None:
        self.statuses[file.source_path] = (status, None)
        self.processed.add(file.sha256)


def _run(files: list[LandingFile], store: _FakeBronzeStore) -> IngestionReport:
    return IngestLandingUseCase(_FakeLandingSource(files), _FakeFitParser(), store).run()


def test_loads_fit_and_json_and_ignores_other_files() -> None:
    store = _FakeBronzeStore()

    report = _run([_file("a.fit", "fit"), _file("s.json", "json"), _file("x.txt", "other")], store)

    assert report == IngestionReport(
        run_id=7, files_seen=3, files_loaded=2, files_ignored=1, rows_loaded=3
    )
    assert store.statuses["x.txt"] == ("ignored", None)
    assert store.finished == report


def test_skips_files_already_processed() -> None:
    file = _file("a.fit", "fit")
    store = _FakeBronzeStore(processed={file.sha256})

    report = _run([file], store)

    assert report.files_skipped == 1
    assert report.files_loaded == 0
    assert store.statuses == {}


def test_same_content_under_two_paths_is_loaded_once() -> None:
    store = _FakeBronzeStore()
    loose = _file("a.fit", "fit", b"same")
    zipped = _file("export.zip!a.fit", "fit", b"same")

    report = _run([loose, zipped], store)

    assert (report.files_loaded, report.files_skipped) == (1, 1)


def test_bad_file_is_recorded_as_failed_and_run_continues() -> None:
    store = _FakeBronzeStore()
    files = [
        _file("bad.fit", "fit", b"corrompido"),
        _file("bad.json", "json", b"{nope"),
        _file("ok.fit", "fit"),
    ]

    report = _run(files, store)

    assert (report.files_failed, report.files_loaded) == (2, 1)
    assert store.statuses["bad.fit"] == ("failed", "FitParseError: truncado")
    assert store.statuses["bad.json"][0] == "failed"
    assert store.finished == report
