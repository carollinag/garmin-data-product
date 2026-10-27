import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.ingestion.factories import fit_run_bytes
from tests.transform.test_dbt_build import _FIRST_RUN, _PROJECT_DIR, _SECOND_RUN, _ingest


@pytest.fixture(scope="session")
def gold_warehouse(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Warehouse com bronze + silver + gold de duas corridas sintéticas (uma vez por sessão).

    O dbt roda em outro processo, como na vida real: no mesmo processo ele deixaria o arquivo
    aberto e o dashboard não conseguiria abrir em modo somente leitura. Só leitura: testes que
    escrevem no warehouse devem criar o seu.
    """
    tmp_path = tmp_path_factory.mktemp("gold")
    landing, warehouse = tmp_path / "landing", tmp_path / "warehouse.duckdb"
    landing.mkdir()
    (landing / "1_ACTIVITY.fit").write_bytes(
        fit_run_bytes(start=_FIRST_RUN, segments_s=(60, 60), pause_s=30, serial_number=1)
    )
    (landing / "2_ACTIVITY.fit").write_bytes(
        fit_run_bytes(start=_SECOND_RUN, segments_s=(90,), serial_number=1)
    )
    _ingest(landing, warehouse)
    subprocess.run(
        [
            sys.executable, "-c", "from dbt.cli.main import cli; cli()", "build",
            "--project-dir", str(_PROJECT_DIR),
            "--profiles-dir", str(_PROJECT_DIR),
            "--target-path", str(tmp_path / "dbt_target"),
            "--log-path", str(tmp_path / "dbt_logs"),
            "--quiet",
        ],
        env={**os.environ, "WAREHOUSE_PATH": str(warehouse)},
        cwd=tmp_path,
        check=True,
    )
    return warehouse
