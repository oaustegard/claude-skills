#!/usr/bin/env python3
"""Improve an agent skill from a model's failed attempts, with headless Claude Code.

  run    Try a skill on tasks. Each try is a fresh session with only that skill installed. Grade every result.
  edit   Give an editor model the skill and the graded PRACTICE attempts; it edits a copy.
  report Print passes and cost for one or more run folders.

tasks.json: [{"name": "venn", "split": "practice" or "held_out", "prompt": "...", "files": "optional/folder"}]
Grader: a command, called as `CMD TASK_NAME WORK_DIR`. Exit 0 = pass. Exit 1 = fail, one problem per line on
stdout. A crash, a hang, exit 1 with nothing on stdout, or any other exit code is a grader error: the run is recorded
as ungraded, never as a failure. A run that reaches the time or dollar limit is a failure.

A work directory is all the model's output: treat it as untrusted, and if grading executes it or someone else's
code, make the grader command run that in a sandbox.
"""
import argparse, concurrent.futures, json, os, pathlib, re, shlex, shutil, subprocess, sys, tempfile

FILE_TOOLS = "Read,Write,Edit,Glob,Grep"


def claude(cwd, prompt, model, effort, tools, budget, timeout, hide):
    """Run one headless session; return its events. `hide` paths are empty inside it (Linux, root)."""
    cmd = ["claude", "-p", "--model", model, "--effort", effort, "--tools", tools, "--allowedTools", tools,
           "--permission-mode", "acceptEdits", "--setting-sources", "project", "--strict-mcp-config",
           "--max-budget-usd", str(budget), "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
    if hide:
        mounts = "".join(f"mount -t tmpfs x {shlex.quote(str(pathlib.Path(h).resolve()))} && " for h in hide)
        cmd = ["unshare", "-m", "sh", "-c", f"mount --make-rprivate / && {mounts}exec \"$@\"", "sh", *cmd]
    # These carry the parent session's folders and plugins into the child, whatever --setting-sources says.
    drop = ("CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD", "CLAUDE_ADDITIONAL_DIRECTORIES", "CLAUDE_CODE_PLUGIN_DIRS")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    try:
        p = subprocess.run(cmd, cwd=cwd, input=prompt, text=True, capture_output=True, timeout=timeout, env=env)
        out, err = p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = f"timed out after {timeout} s"
    events = []
    for line in out.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    return events, err


def extras(events):
    """Plugins that are not built in: each can add skills or hooks, so the run did not measure the skill alone."""
    init = next((e for e in events if e.get("subtype") == "init"), {})
    return [p["name"] for p in init.get("plugins", []) if not str(p.get("source", "")).endswith("@builtin")]


def outcome(events):
    r = next((e for e in reversed(events) if e.get("type") == "result"), None)
    return (r.get("total_cost_usd"), (r.get("duration_ms") or 0) / 1000, bool(r.get("is_error"))) if r else (None, None, True)


def hit_limit(events, err):
    r = next((e for e in reversed(events) if e.get("type") == "result"), {})
    return err.startswith("timed out after") or str(r.get("subtype", "")).startswith("error_max_")


def opened(events, name):
    """Did the session load the skill, through the Skill tool or by reading its files?"""
    for e in events:
        for c in e["message"]["content"] if e.get("type") == "assistant" else []:
            if c.get("type") == "tool_use":
                if c["name"] == "Skill" and c["input"].get("skill", "").split(":")[-1] == name:
                    return True
                if f"skills/{name}/" in json.dumps(c["input"]):
                    return True
    return False


def grade(command, task, work, timeout=300):
    """(passed, problems); passed is None when the grader itself failed."""
    try:
        g = subprocess.run([*shlex.split(command), task, str(work.resolve())], text=True, errors="replace", capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, [f"grader error: no answer in {timeout} s"]
    except OSError as e:
        return None, [f"grader error: {e}"]
    problems = [l for l in g.stdout.splitlines() if l.strip()]
    if g.returncode == 0:
        return True, []
    if g.returncode == 1 and problems and "Traceback (most recent call last)" not in g.stderr:
        return False, problems
    return None, [f"grader error, exit {g.returncode}: {g.stderr.strip()[-300:] or 'nothing on stdout or stderr'}"]


def steps(events):
    """What the model said and did, for the editor to read."""
    log = []
    for e in events:
        if e.get("type") != "assistant":
            continue
        for c in e["message"]["content"]:
            if c.get("type") == "text":
                log.append("SAYS: " + c["text"])
            elif c.get("type") == "tool_use":
                log.append(f"USES {c['name']}: {json.dumps(c['input'], ensure_ascii=False)[:1500]}")
    return "\n\n".join(log)


def skill_name(skill):
    m = re.search(r"^name:\s*[\"']?([\w-]+)", (pathlib.Path(skill) / "SKILL.md").read_text(), re.M)
    return m.group(1) if m else sys.exit(f"{skill}/SKILL.md has no name in its frontmatter")


def one(a, task, n, out):
    d = out / f"{task['name']}-{n}"
    d.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="skill-run-") as tmp:
        work = pathlib.Path(tmp)
        if task.get("files"):
            shutil.copytree(a.tasks.parent / task["files"], work, dirs_exist_ok=True)
        name = None
        if a.skill:
            name = skill_name(a.skill)
            shutil.copytree(a.skill, work / ".claude/skills" / name)
        events, err = claude(work, task["prompt"], a.model, a.effort, a.tools + (",Skill" if name else ""), a.budget, a.timeout, a.hide)
        shutil.rmtree(work / ".claude", ignore_errors=True)
        shutil.copytree(work, d / "work", symlinks=True)
    cost, sec, broken = outcome(events)
    used = opened(events, name) if name else None
    if hit_limit(events, err):
        passed, problems = False, [f"stopped at the limit of {a.timeout} s or ${a.budget}"]
    elif broken:
        passed, problems = None, ["session did not finish: " + (err.strip()[-300:] or "no result")]
    else:
        passed, problems = grade(a.grader, task["name"], d / "work")
    rec = dict(task=task["name"], split=task["split"], run=n, passed=passed, problems=problems, skill_used=used,
               cost_usd=cost, seconds=sec, model=a.model, effort=a.effort, extra_plugins=extras(events))
    (d / "result.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    (d / "prompt.txt").write_text(task["prompt"])
    (d / "steps.md").write_text(steps(events))
    return rec


def load(folder):
    return [json.loads(p.read_text()) for p in sorted(pathlib.Path(folder).glob("*/result.json"))]


def report(folders, details=False):
    """Held-out failures are listed only on request: an edit made after reading them turns those tasks into practice."""
    for f in folders:
        rs = load(f)
        if not rs:
            sys.exit(f"no results in {f}")
        for split in ("practice", "held_out"):
            r = [x for x in rs if x["split"] == split]
            if not r:
                continue
            graded = [x for x in r if x["passed"] is not None]
            costs = [x["cost_usd"] for x in r if x["cost_usd"] is not None]
            line = f"{f} {split}: {sum(x['passed'] for x in graded)}/{len(graded)} passed"
            if len(graded) < len(r):
                line += f", {len(r) - len(graded)} UNGRADED"
            unused = sum(x["skill_used"] is False for x in r)
            if unused:
                line += f", skill never opened in {unused}"
            if any(x["extra_plugins"] for x in r):
                line += f", extra plugins loaded: {sorted({p for x in r for p in x['extra_plugins']})}"
            print(line + (f", ${sum(costs) / len(costs):.4f} a run" if costs else ""))
            for x in r:
                if x["passed"] is None or (not x["passed"] and (split == "practice" or details)):
                    print(f"  {x['task']}-{x['run']}: " + "; ".join(x["problems"][:3])[:300])


def cmd_run(a):
    tasks = json.loads(a.tasks.read_text())
    bad = [t["name"] for t in tasks if t.get("split") not in ("practice", "held_out")]
    if bad:
        sys.exit(f"split must be practice or held_out: {bad}")
    if len({t["name"] for t in tasks}) != len(tasks):
        sys.exit("task names must be unique across both splits")
    tasks = [t for t in tasks if t["split"] == a.split and (not a.only or t["name"] in a.only)]
    if not tasks:
        sys.exit(f"no matching {a.split} tasks")
    if a.out.exists():
        sys.exit(f"{a.out} exists; use a new folder for each run")
    if a.skill:
        skill_name(a.skill)  # fail before --out is created
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for f in [ex.submit(one, a, t, n, a.out) for t in tasks for n in range(1, a.reps + 1)]:
            f.result()
    report([a.out])


EDIT_PROMPT = """Improve the agent skill in `skill/` so that {model} succeeds with it.

- `attempts/<task>-<n>/` are practice runs with the current skill: `prompt.txt` is the request, `work/` is what the model produced, `result.json` holds what the grader found wrong, and `steps.md` is what the model read and did.
{source}
Work in this order:
1. For each miss, decide its cause from the files: a fact the skill lacks, a rule stated badly or left open, a rule the model read past, or a slip. If the output looks right and the grader's complaint looks wrong, change nothing for it and report it.
2. Confirm every fact you add or change{confirm}. Do not guess.
3. Edit `skill/` in place with the smallest rule that fixes the general cause, and say where the rule stops applying. Add an example only for a form that is hard to put into words.
4. Never copy a name, number or label from the practice requests into the skill. It will be scored on requests you have not seen.
5. Keep what already works, and keep the frontmatter `name`. The reader pays for every line.
6. Reread the edited files once for contradictions.

End with one line per change and the miss it answers, then any grader complaint you believe is wrong."""


def cmd_edit(a):
    rs = load(a.attempts)
    if not rs:
        sys.exit(f"no results in {a.attempts}")
    if any(r["split"] != "practice" for r in rs):
        sys.exit("refusing: these attempts include held-out tasks, and the editor must never see those")
    if any(r["passed"] is None for r in rs):
        sys.exit("refusing: some attempts are ungraded; fix the grader or the runs first")
    if a.out.exists():
        sys.exit(f"{a.out} exists")
    with tempfile.TemporaryDirectory(prefix="skill-edit-") as tmp:
        t = pathlib.Path(tmp)
        shutil.copytree(a.skill, t / "skill")
        shutil.copytree(a.attempts, t / "attempts", symlinks=True)
        if a.source:
            shutil.copytree(a.source, t / "source", symlinks=True)
        prompt = EDIT_PROMPT.format(
            model=rs[0]["model"],
            source="- `source/` is the ground truth for the subject of the skill.\n" if a.source else "",
            confirm=" in `source/`" if a.source else " against the attempts")
        events, err = claude(t, prompt, a.model, a.effort, FILE_TOOLS, a.budget, a.timeout, a.hide)
        cost, sec, broken = outcome(events)
        if broken:
            sys.exit("editor did not finish: " + (err.strip()[-500:] or "no result"))
        shutil.copytree(t / "skill", a.out)
    print(next((e.get("result", "") for e in reversed(events) if e.get("type") == "result"), ""))
    print(f"\nedited copy: {a.out}  (${cost:.2f}, {sec:.0f} s)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("run"); r.set_defaults(f=cmd_run)
    r.add_argument("--skill", type=pathlib.Path, help="skill folder; omit to measure the model without a skill")
    r.add_argument("--tasks", type=pathlib.Path, required=True)
    r.add_argument("--split", choices=["practice", "held_out"], required=True)
    r.add_argument("--grader", required=True)
    r.add_argument("--only", action="append", help="run just this task; repeatable")
    r.add_argument("--reps", type=int, default=2)
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--tools", default=FILE_TOOLS, help="tools the runs may use (default: %(default)s)")
    r.add_argument("--model", default="claude-haiku-5-5"); r.add_argument("--effort", default="high")
    r.add_argument("--budget", type=float, default=0.5, help="dollar cap per session")
    e = s.add_parser("edit"); e.set_defaults(f=cmd_edit)
    e.add_argument("--skill", type=pathlib.Path, required=True)
    e.add_argument("--attempts", type=pathlib.Path, required=True, help="a practice run folder")
    e.add_argument("--source", type=pathlib.Path, help="folder with the ground truth: docs, schema, source code")
    e.add_argument("--model", default="claude-opus-5-6"); e.add_argument("--effort", default="low")
    e.add_argument("--budget", type=float, default=2.0, help="dollar cap for the editor")
    for x in (r, e):
        x.add_argument("--out", type=pathlib.Path, required=True)
        x.add_argument("--timeout", type=int, default=1500)
        x.add_argument("--hide", action="append", default=[], help="folder to make empty inside the session (Linux, root); repeatable")
    q = s.add_parser("report"); q.set_defaults(f=lambda a: report(a.folders, a.details)); q.add_argument("folders", nargs="+")
    q.add_argument("--details", action="store_true", help="also list held-out failures")
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
