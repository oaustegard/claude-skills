"""Re-running the installer without a terminal must say what it found."""
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "install-mcp-server.sh"

pytestmark = pytest.mark.skipif(
    not all(shutil.which(t) for t in ("bash", "node", "npm", "git")), reason="needs node, npm, git")


def run(d):
    return subprocess.run(["bash", str(SCRIPT), str(d)], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=60)


def test_existing_build_is_kept(tmp_path):
    d = tmp_path / "my server"
    (d / "build").mkdir(parents=True)
    (d / "build" / "index.js").write_text("")
    p = run(d)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "Using existing installation" in p.stdout


def test_unbuilt_directory_is_not_reported_as_installed(tmp_path):
    p = run(tmp_path)
    assert p.returncode == 1
    assert "build/index.js" in p.stdout
    assert tmp_path.exists()
