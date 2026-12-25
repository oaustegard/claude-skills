"""The import lines documented for this skill run from an installed skill folder."""

import re
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]


def test_documented_imports_run(tmp_path):
    ran = 0
    for md in SKILL.rglob("*.md"):
        if md.name == "CHANGELOG.md":
            continue
        text = md.read_text().replace("${CLAUDE_SKILL_DIR}", str(SKILL))
        assert "from invoking_github import" not in text, md
        for block in re.findall(r"```python\n(.*?)```", text, re.S):
            if not re.search(r"^\s*from github_client import", block, re.M):
                continue
            lines = [l.strip() for l in block.splitlines()
                     if re.match(r"\s*(import sys$|sys\.path\.|from github_client import [^(]+$)", l)]
            if not any(l.startswith("sys.path") for l in lines):
                continue
            run = subprocess.run([sys.executable, "-B", "-c", "\n".join(lines)],
                                 cwd=tmp_path, capture_output=True, text=True)
            assert run.returncode == 0, f"{md}: {lines}\n{run.stderr}"
            ran += 1
    assert ran
