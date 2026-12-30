"""analyze.sh with stub pandas / ydata_profiling: extension case and quotes in the filename."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "analyze.sh"


@pytest.mark.parametrize("name", ["data.CSV", 'my "best" data.csv'])
def test_analyze_accepts(tmp_path, name):
    (tmp_path / "pandas.py").write_text(
        "class D:\n    columns = [1]\n    def __len__(self): return 1\n"
        "def read_csv(*a, **k): return D()\n")
    (tmp_path / "ydata_profiling.py").write_text(
        "class ProfileReport:\n    def __init__(self, *a, **k): pass\n"
        "    def to_file(self, p): open(p, 'w').close()\n")
    (tmp_path / name).write_text("a\n1\n")
    env = dict(os.environ, VENV_PYTHON=sys.executable, OUTPUT_DIR=str(tmp_path), PYTHONPATH=str(tmp_path))
    done = subprocess.run(["bash", str(SCRIPT), str(tmp_path / name)], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "eda_report.json").exists()
