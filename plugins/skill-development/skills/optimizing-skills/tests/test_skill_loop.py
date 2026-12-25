"""skill_loop.py against a stand-in `claude` on PATH, so no model is called."""
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "skill_loop.py"


def loop(tmp_path, *args):
    fake = tmp_path / "bin" / "claude"
    if not fake.exists():
        fake.parent.mkdir()
        event = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.01, "duration_ms": 1}
        fake.write_text(f"#!/bin/sh\ncat >/dev/null\necho '{json.dumps(event)}'\n")
        fake.chmod(0o755)
    env = dict(os.environ, PATH=f"{fake.parent}{os.pathsep}{os.environ['PATH']}")
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=tmp_path, env=env, text=True, capture_output=True)


def run_args(tmp_path, grader, *more):
    (tmp_path / "tasks.json").write_text(json.dumps([{"name": "p1", "split": "practice", "prompt": "hi"}]))
    return ("run", "--tasks", "tasks.json", "--split", "practice", "--reps", "1", "--grader", grader, "--out", "r", *more)


def test_grader_that_cannot_start_leaves_the_run_ungraded(tmp_path):
    p = loop(tmp_path, *run_args(tmp_path, "./no-such-grader"))
    assert p.returncode == 0, p.stderr
    rec = json.loads((tmp_path / "r" / "p1-1" / "result.json").read_text())
    assert rec["passed"] is None and "grader error" in rec["problems"][0]
    assert "UNGRADED" in p.stdout


def test_grader_output_that_is_not_utf8_is_still_a_failure(tmp_path):
    (tmp_path / "g.sh").write_text("printf 'caf\\351 is wrong\\n'\nexit 1\n")
    p = loop(tmp_path, *run_args(tmp_path, "sh " + str(tmp_path / "g.sh")))
    assert p.returncode == 0, p.stderr
    assert json.loads((tmp_path / "r" / "p1-1" / "result.json").read_text())["passed"] is False


def test_bad_skill_folder_does_not_use_up_the_out_folder(tmp_path):
    p = loop(tmp_path, *run_args(tmp_path, "true", "--skill", "no such skill"))
    assert p.returncode != 0
    assert not (tmp_path / "r").exists()


def test_report_of_a_folder_without_results_fails(tmp_path):
    p = loop(tmp_path, "report", "mistyped folder")
    assert p.returncode != 0
    assert "mistyped folder" in p.stderr
