"""The broker run against a fake `agy` under a temporary HOME."""
import os
import subprocess
import sys
from pathlib import Path

BROKER = Path(__file__).resolve().parent.parent / "scripts" / "agy_auth_broker.py"
URL = "https://accounts.google.com/o/oauth2/auth?client_id=123&redirect_uri=x&state=xyz"


def test_url_split_across_reads_is_captured_whole(tmp_path):
    agy = tmp_path / ".local" / "bin" / "agy"
    agy.parent.mkdir(parents=True)
    agy.write_text(
        f"#!{sys.executable}\nimport sys, time\n"
        f"sys.stdout.write({URL[:50]!r}); sys.stdout.flush(); time.sleep(0.5)\n"
        f"sys.stdout.write({URL[50:]!r} + '\\n')\n")
    agy.chmod(0o755)
    state = tmp_path / "state dir"
    env = dict(os.environ, HOME=str(tmp_path), AGY_BROKER_DIR=str(state))
    subprocess.run([sys.executable, str(BROKER)], env=env, timeout=30, check=True)
    assert (state / "url").read_text() == URL
