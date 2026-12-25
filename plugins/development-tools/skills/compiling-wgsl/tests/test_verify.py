import os
import subprocess
import sys
from pathlib import Path

VERIFY = Path(__file__).resolve().parents[1] / "scripts" / "verify.py"


def test_minify_empty_file_does_not_crash(tmp_path):
    (tmp_path / "empty.wgsl").write_text("")
    run = subprocess.run([sys.executable, str(VERIFY), "minify", "empty.wgsl"], cwd=tmp_path,
                         capture_output=True, text=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert "ZeroDivisionError" not in run.stderr
    assert "size 0 -> 0 bytes" in run.stdout
