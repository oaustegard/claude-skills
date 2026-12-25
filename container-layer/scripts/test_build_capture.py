"""Regression tests: what gets installed, fetched and recorded. No network."""

import http.server
import os
import subprocess
import sys
import threading
from functools import partial
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import containerfile as cf  # noqa: E402

SHIM = Path(__file__).resolve().parent / "uv_shim.sh"


def _run_capture(monkeypatch, cmd):
    seen = []

    def fake(c, **kw):
        seen.append(c)
        return subprocess.CompletedProcess(c, 0, "", "")

    monkeypatch.setattr(cf.subprocess, "run", fake)
    ex = cf.ContainerfileExecutor("")
    ex._exec_run(cf.Instruction(1, "RUN", cmd, cmd))
    return seen[0], ex.snapshot_paths


def test_break_system_packages_goes_to_pip_not_apt(monkeypatch):
    cmd, _ = _run_capture(monkeypatch, "apt-get install -y zstd && pip install x")
    assert cmd == "apt-get install -y zstd && pip install --break-system-packages x"


@pytest.mark.parametrize("cmd", ["apt-get -y install zstd", "pip3 install x"])
def test_install_variants_are_snapshotted(monkeypatch, cmd):
    assert _run_capture(monkeypatch, cmd)[1]


def test_modified_file_is_in_the_diff(tmp_path):
    (tmp_path / "mod.py").write_text("v1")
    (tmp_path / "same.py").write_text("v1")
    base = cf.snapshot_baseline([str(tmp_path)])
    (tmp_path / "mod.py").write_text("v2 longer")
    assert cf.diff_paths(base, [str(tmp_path)]) == [str(tmp_path / "mod.py")]


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    root = tmp_path / "www"
    root.mkdir()
    (root / "bad.tar.gz").write_text("not a tarball")
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


@pytest.mark.parametrize("name", ["missing.txt", "bad.tar.gz"])
def test_failed_fetch_raises(server, tmp_path, name):
    with pytest.raises(RuntimeError):
        cf.ContainerfileExecutor("")._fetch_url(f"{server}/{name}", str(tmp_path))


def test_uv_shim_records_every_install_safely(tmp_path):
    (tmp_path / "uv").write_text("#!/bin/sh\nexit 0\n")
    (tmp_path / "uv").chmod(0o755)
    spec = tmp_path / "my Containerfile"
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}")
    script = ('source "$1" "$2"; uv pip install requests-toolbelt; uv pip install requests; '
              'uv pip install "numpy>=2,<3"; uv pip install -r "req file.txt"; '
              'uv pip install "it\'s \\$HOME"')
    subprocess.run(["bash", "-c", script, "_", str(SHIM), str(spec)], env=env,
                   cwd=tmp_path, check=True, capture_output=True)
    lines = spec.read_text().splitlines()
    assert "RUN uv pip install --system requests" in lines
    # Each recorded line must reach uv with the same arguments when replayed.
    replay = [subprocess.run(["bash", "-c", "uv() { printf '%s|' \"$@\"; }; " + l[4:]],
                             cwd=tmp_path, capture_output=True, text=True).stdout
              for l in lines]
    assert "pip|install|--system|numpy>=2,<3|" in replay
    assert "pip|install|--system|-r|req file.txt|" in replay
    assert "pip|install|--system|it's $HOME|" in replay
