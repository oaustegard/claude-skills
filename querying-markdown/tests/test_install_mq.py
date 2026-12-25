import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "install-mq.sh"


def _stub(path, body):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


def test_falls_back_to_curl_when_gh_download_fails(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _stub(bin_dir / "gh", "echo 'HTTP 403: API rate limit exceeded' >&2\nexit 1\n")
    _stub(
        bin_dir / "curl",
        'while [ "$1" != "-o" ]; do shift; done\n'
        "printf '#!/bin/sh\\necho mq stub\\n' > \"$2\"\n",
    )
    dest = tmp_path / "mq"
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "MQ_DEST": str(dest), "TMPDIR": str(tmp_path)}

    run = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)

    assert run.returncode == 0, run.stderr
    assert os.access(dest, os.X_OK)


def test_dest_outside_path_still_succeeds(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _stub(
        bin_dir / "curl",
        'while [ "$1" != "-o" ]; do shift; done\n'
        "printf '#!/bin/sh\\necho mq stub\\n' > \"$2\"\n",
    )
    _stub(bin_dir / "gh", "exit 1\n")
    dest = tmp_path / "elsewhere" / "mq"
    dest.parent.mkdir()
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "MQ_DEST": str(dest), "TMPDIR": str(tmp_path)}

    run = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)

    assert run.returncode == 0, run.stderr
    assert "Installed: mq stub" in run.stdout
    assert "not on PATH" in run.stdout
