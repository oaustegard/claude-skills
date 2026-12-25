import os
import subprocess
from pathlib import Path

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "assets"

# Fakes that answer the way the real tools do: only the right flag prints a version.
FAKES = {
    "go": '[ "$1" = version ] && echo "go version go1.0" || echo "flag provided but not defined: -version"',
    "tmux": '[ "$1" = -V ] && echo "tmux 3.4" || echo "usage: tmux"',
    "java": 'echo "Picked up JAVA_TOOL_OPTIONS: -Dx=1" >&2; echo "openjdk 21"',
    "unzip": '[ "$1" = -v ] && echo "UnZip 6.00" || echo "caution: both -n and -o specified"',
    "zip": '[ "$1" = -v ] && printf "Copyright x\\nThis is Zip 3.0\\n" || echo "Copyright x"',
}


def run(tmp_path, script, *args):
    for name, body in FAKES.items():
        fake = tmp_path / name
        fake.write_text(f"#!/bin/sh\n{body}\n")
        fake.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", HOME=str(tmp_path))
    return subprocess.run(["bash", str(ASSETS / script), *args], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("script,args", [("check-tools.sh", []),
                                         ("environment-diagnostic.sh", ["tools"])])
def test_versions(tmp_path, script, args):
    out = run(tmp_path, script, *args).stdout
    for line in ("go: go version go1.0", "tmux: tmux 3.4", "java: openjdk 21"):
        assert line in out
    if args:
        assert "unzip: UnZip 6.00" in out
        assert "zip: This is Zip 3.0" in out


def test_report_file_holds_the_report(tmp_path):
    r = run(tmp_path, "environment-diagnostic.sh", "tools", "my report é.txt")
    report = (tmp_path / "my report é.txt").read_text()
    assert "tmux: tmux 3.4" in report and "Summary" in report
    assert "tmux: tmux 3.4" in r.stdout


def test_unwritable_report_fails(tmp_path):
    r = run(tmp_path, "environment-diagnostic.sh", "tools", "no/such/dir.txt")
    assert r.returncode != 0 and "saved to" not in r.stdout


def test_unknown_mode_is_not_success(tmp_path):
    r = run(tmp_path, "environment-diagnostic.sh", "bogus")
    assert r.returncode != 0 and "All required tools present" not in r.stdout
