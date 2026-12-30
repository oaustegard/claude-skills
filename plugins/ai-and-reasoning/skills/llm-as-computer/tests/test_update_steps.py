"""Run SKILL.md's "Updating from Repo" block against a fake GitHub."""

import os
import re
import subprocess
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
LOCAL = ("isa_lite.py", "programs.py", "runner.py")

# Upstream has src/executor.mojo only; every other path is a 404, which curl
# writes to stdout with exit 0 unless given -f.
FAKE_CURL = r"""#!/bin/bash
out=""; fail=""; url=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out=$2; shift ;;
    -H) shift ;;
    -*) case "$1" in *f*) fail=1 ;; esac ;;
    *) url=$1 ;;
  esac
  shift
done
case "$url" in
  */contents/src/executor.mojo*) body="UPSTREAM" ;;
  *) [ -n "$fail" ] && exit 22; body='{"message":"Not Found"}' ;;
esac
if [ -n "$out" ]; then echo "$body" > "$out"; else echo "$body"; fi
"""


def run_block(tmp_path, curl=FAKE_CURL):
    text = (SKILL / "SKILL.md").read_text()
    block = re.search(r"## Updating from Repo.*?```bash\n(.*?)```", text, re.S).group(1)
    src = tmp_path / "src"
    src.mkdir()
    for name in (*LOCAL, "executor.mojo"):
        (src / name).write_text("original\n")
    (src / "setup.sh").write_text("true\n")
    fake = tmp_path / "bin" / "curl"
    fake.parent.mkdir()
    fake.write_text(curl)
    fake.chmod(0o755)
    env = {**os.environ, "CLAUDE_SKILL_DIR": str(tmp_path),
           "PATH": f"{fake.parent}:{os.environ['PATH']}"}
    subprocess.run(["bash", "-c", block], env=env, check=False, capture_output=True)
    return src


def test_update_keeps_skill_only_files(tmp_path):
    src = run_block(tmp_path)
    for name in LOCAL:
        assert (src / name).read_text() == "original\n", name
    assert (src / "executor.mojo").read_text() == "UPSTREAM\n"


def test_failed_download_keeps_executor(tmp_path):
    src = run_block(tmp_path, curl="#!/bin/bash\nexit 22\n")
    assert (src / "executor.mojo").read_text() == "original\n"
