"""Run SKILL.md's retry loop against a stub curl (no network)."""
import os
import re
import subprocess
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"


def test_timeout_is_retried(tmp_path):
    loop = re.search(r"## Retry Pattern.*?```bash\n(.*?)```", SKILL.read_text(encoding="utf-8"), re.S).group(1)
    stub = tmp_path / "curl"
    # first call times out with no output (curl exit 28), second succeeds
    stub.write_text('#!/bin/sh\nif [ -e "$MARK" ]; then echo "Title: ok"; else : > "$MARK"; exit 28; fi\n')
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "MARK": str(tmp_path / "called")}
    run = subprocess.run(["bash", "-c", loop], env=env, capture_output=True, text=True, timeout=20)
    assert "Title: ok" in run.stdout
