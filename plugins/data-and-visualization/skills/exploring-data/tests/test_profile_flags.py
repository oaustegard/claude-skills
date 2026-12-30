"""profile_large.py quality flags on a file with no rows."""
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("duckdb")
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "profile_large.py"


def test_header_only_csv_has_no_id_like_flags(tmp_path):
    src = tmp_path / "empty rows.csv"
    src.write_text("city,name\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(src)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "id-like" not in r.stdout
