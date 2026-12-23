"""optimizing-skills/scripts/skill_loop.py: what counts as a pass, a failure or an ungraded run, with a stand-in for `claude`."""
import json, os, subprocess, sys
from pathlib import Path

LOOP = Path(__file__).resolve().parents[2] / "optimizing-skills/scripts/skill_loop.py"
CLAUDE = '''#!%s
import json, sys, time
n = sys.stdin.read().split()[0]
use = {"lookalike": ("Write", {"file_path": "demo-skill.txt"}), "loaded": ("Skill", {"skill": "demo-skill"})}.get(n)
print(json.dumps({"type": "system", "subtype": "init", "plugins": []}))
if use: print(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": use[0], "input": use[1]}]}}))
sys.stdout.flush()
if n == "slow": time.sleep(30)
r = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.01, "duration_ms": 5}
if n == "budget": r.update(subtype="error_max_budget_usd", is_error=True)
if n == "apierror": r.update(is_error=True)
print(json.dumps(r))
''' % sys.executable
GRADER = '''import sys
n = sys.argv[1]
if n == "crash": raise ValueError("bad json")
if n == "quiet": sys.exit(1)
if n in ("fails", "secret"): print("missing title"); sys.exit(1)
'''
WANT = {"lookalike": True, "loaded": True, "fails": False, "slow": False, "budget": False, "apierror": None, "crash": None, "quiet": None}


def loop(tmp, *args):
    env = {**os.environ, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}"}
    return subprocess.run([sys.executable, str(LOOP), *map(str, args)], cwd=tmp, env=env, text=True, capture_output=True)


def setup(tmp):
    (tmp / "bin").mkdir(); (tmp / "bin/claude").write_text(CLAUDE); (tmp / "bin/claude").chmod(0o755)
    (tmp / "g.py").write_text(GRADER)
    (tmp / "skill").mkdir(); (tmp / "skill/SKILL.md").write_text("---\nname: demo-skill\ndescription: x\n---\n")
    tasks = [dict(name=n, split="practice", prompt=n) for n in WANT] + [dict(name="secret", split="held_out", prompt="secret")]
    (tmp / "t.json").write_text(json.dumps(tasks))
    return ["run", "--skill", "skill", "--tasks", "t.json", "--reps", 1, "--grader", f"{sys.executable} {tmp / 'g.py'}"]


def test_outcomes(tmp_path):
    run = setup(tmp_path)
    p = loop(tmp_path, *run, "--split", "practice", "--timeout", 5, "--out", "a")
    got = {n: json.loads((tmp_path / f"a/{n}-1/result.json").read_text()) for n in WANT}
    assert {n: r["passed"] for n, r in got.items()} == WANT
    assert (got["lookalike"]["skill_used"], got["loaded"]["skill_used"]) == (False, True)
    assert "2/5 passed, 3 UNGRADED" in p.stdout


def test_held_out_stays_hidden(tmp_path):
    run = setup(tmp_path)
    p = loop(tmp_path, *run, "--split", "held_out", "--out", "b")
    assert "0/1 passed" in p.stdout and "missing title" not in p.stdout
    assert "missing title" in loop(tmp_path, "report", "--details", "b").stdout
    e = loop(tmp_path, "edit", "--skill", "skill", "--attempts", "b", "--out", "c")
    assert e.returncode != 0 and "held-out" in e.stderr and not (tmp_path / "c").exists()
