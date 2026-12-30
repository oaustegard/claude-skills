import shutil
import subprocess
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"


@pytest.mark.skipif(not shutil.which("mojo"), reason="needs mojo")
def test_benchmark_example_runs(tmp_path):
    code = SKILL.read_text(encoding="utf-8").split(
        "cat > /home/claude/fib.mojo << 'EOF'\n")[1].split("\nEOF\n")[0]
    (tmp_path / "fib.mojo").write_text(code + "\n")
    r = subprocess.run(["mojo", "fib.mojo"], cwd=tmp_path,
                       capture_output=True, text=True, timeout=200)
    assert r.returncode == 0, r.stderr
    assert "Mojo: mean =" in r.stdout
