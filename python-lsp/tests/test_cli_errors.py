"""Bad CLI input gets a one-line message, not a traceback. Needs no pyright."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
CLI = SKILL / "scripts" / "lsp_client.py"
FIXTURE = SKILL / "tests" / "fixture"


@pytest.mark.parametrize("args", [
    ["diagnostics"],
    ["symbols"],
    ["definition"],
    ["references", "pkg/models.py", "1"],
    ["hover", "pkg/models.py", "one", "2"],
    ["nonsense"],
    ["diagnostics", "no_such.py"],
    ["hover", "no_such.py", "0", "0"],
])
def test_bad_input_is_one_line(args):
    p = subprocess.run([sys.executable, str(CLI), str(FIXTURE), *args],
                       capture_output=True, text=True, timeout=60,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert p.returncode == 2, p.stderr
    assert "Traceback" not in p.stderr and len(p.stderr.strip().splitlines()) == 1, p.stderr
