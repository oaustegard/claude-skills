"""install.sh run against a fake curl, installing into a temporary folder."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "install.sh"

FAKE_CURL = r'''#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
url = next(a for a in args if a.startswith("http"))
out = args[args.index("-o") + 1] if "-o" in args else None
mode = os.environ.get("MODE", "ok")
if "api.github.com" in url:
    if mode == "api_blocked":
        sys.exit(6)
    body, code = '[\n  {\n    "name": "alpha",\n    "type": "dir"\n  }\n]\n', 200
elif mode == "raw_blocked":
    body, code = "", 0
elif mode == "rate_limited":
    body, code = "429: Too Many Requests", 429
    # only the download is limited, not an existence probe
    if out == "/dev/null" and "-w" not in args:
        body, code = "", 200
else:
    body, code = "new skill\n", 200
if code == 0:
    if "-w" in args: print("000", end="")
    sys.exit(6)
if code >= 400 and any(a.startswith("-") and not a.startswith("--") and "f" in a for a in args):
    sys.exit(22)
if out: open(out, "w").write(body)
else: sys.stdout.write(body)
if "-w" in args: print(code, end="")
'''


def run(tmp_path, mode="ok"):
    bin_dir, skills = tmp_path / "bin", tmp_path / "skills dir"
    bin_dir.mkdir(exist_ok=True)
    curl = bin_dir / "curl"
    curl.write_text(FAKE_CURL)
    curl.chmod(0o755)
    text = SCRIPT.read_text().replace('SKILLS_DIR="/mnt/skills/user"', f'SKILLS_DIR="{skills}"')
    assert str(skills) in text
    copy = tmp_path / "install.sh"
    copy.write_text(text)
    env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", MODE=mode)
    return subprocess.run(["bash", str(copy)], env=env, capture_output=True, text=True), skills


def test_success_exits_zero(tmp_path):
    result, skills = run(tmp_path)
    assert (skills / "alpha" / "SKILL.md").read_text() == "new skill\n"
    assert result.returncode == 0, result.stdout


def test_blocked_api_is_reported(tmp_path):
    result, _ = run(tmp_path, "api_blocked")
    assert result.returncode != 0
    assert "api.github.com" in result.stdout


def test_blocked_raw_is_not_reported_as_missing_skill(tmp_path):
    result, _ = run(tmp_path, "raw_blocked")
    assert result.returncode != 0
    assert "raw.githubusercontent.com" in result.stdout
    assert "no SKILL.md" not in result.stdout


def test_failed_download_keeps_installed_file(tmp_path):
    installed = tmp_path / "skills dir" / "alpha"
    installed.mkdir(parents=True)
    (installed / "SKILL.md").write_text("good copy\n")
    run(tmp_path, "rate_limited")
    assert (installed / "SKILL.md").read_text() == "good copy\n"
