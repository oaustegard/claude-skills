"""boot.sh run with every write target redirected into tmp_path; no network."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "boot.sh"


def test_boot_continues_without_github_env(tmp_path):
    home = tmp_path / "home"
    dest = home / "muninn-utilities"
    (dest / "muninn_utils").mkdir(parents=True)
    body = SCRIPT.read_text().replace("/home/claude", str(home))
    script = tmp_path / "boot.sh"
    script.write_text(body)
    # Stub git and python3 so nothing is fetched or installed.
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    pth = tmp_path / "x.pth"
    (bin_ / "git").write_text(
        '#!/bin/sh\ncase "$*" in clone*) for a; do d=$a; done; mkdir -p "$d/muninn_utils";; *) echo abc1234;; esac\n')
    (bin_ / "python3").write_text(
        f'#!/bin/sh\nif [ "$1" = - ]; then echo "{pth}"; else echo "{home}"; fi\n')
    for f in bin_.iterdir():
        f.chmod(0o755)
    env = {"PATH": f"{bin_}:{os.environ['PATH']}", "HOME": str(home),
           "MUNINN_PROJECT_DIR": str(tmp_path / "no such project")}
    r = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "muninn-utilities ready" in r.stdout
