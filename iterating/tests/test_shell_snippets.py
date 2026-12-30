import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _block(rel, marker):
    text = (ROOT / rel).read_text(encoding="utf-8")
    return next(b for b in re.findall(r"```bash\n(.*?)```", text, re.S) if marker in b)


def _run(script, cwd, **env):
    base = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    return subprocess.run(["bash", "-c", script], cwd=cwd, env={**base, **env},
                          capture_output=True, text=True)


def test_environment_detection_runs_and_picks_reference(tmp_path):
    script = _block("SKILL.md", "CLAUDE_CODE_REMOTE")
    for env, ref in [({"CLAUDE_CODE_REMOTE": "true"}, "ccotw"), ({"CLAUDECODE": "1"}, "codecli")]:
        r = _run(script, tmp_path, **env)
        assert r.returncode == 0, r.stderr
        assert f"references/{ref}-environment.md" in r.stdout


def test_codecli_retrieval_picks_highest_version(tmp_path):
    for n in (10, 2, 9):
        (tmp_path / f"My Project-WorkLog-v{n}.md").write_text("x")
    r = _run(_block("references/codecli-environment.md", "find ."), tmp_path)
    assert r.stdout.strip() == "./My Project-WorkLog-v10.md"
