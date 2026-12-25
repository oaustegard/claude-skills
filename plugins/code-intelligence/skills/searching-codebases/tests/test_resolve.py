"""Offline tests for resolve.py. The tarball download is stubbed."""

import io
import os
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import resolve


@pytest.fixture
def downloads(tmp_path, monkeypatch):
    """Serve a tarball for the refs in `ok`; record every requested URL."""
    calls, ok = [], {"main", "dev", "feature/x"}

    def fake(url, path):
        calls.append(url)
        ref = url.split("/tar.gz/", 1)[1]
        if ref not in ok:
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        with tarfile.open(path, "w:gz") as tf:
            info = tarfile.TarInfo("repo-x/src/a.py")
            info.size = 2
            tf.addfile(info, io.BytesIO(b"1\n"))

    monkeypatch.setattr(urllib.request, "urlretrieve", fake)
    monkeypatch.setattr(resolve, "WORK_DIR", str(tmp_path / "work"))
    return calls


@pytest.mark.parametrize("url,branch,ref,subdir", [
    ("https://github.com/o/r", None, "main", "repo-x"),
    ("http://github.com/o/r.git", None, "main", "repo-x"),
    ("https://github.com/o/r/tree/dev", None, "dev", "repo-x"),
    ("https://github.com/o/r/tree/feature/x", None, "feature/x", "repo-x"),
    ("https://github.com/o/r/tree/dev/src", None, "dev", "src"),
    ("https://github.com/o/r/tree/dev/src", "main", "main", "repo-x"),
    ("https://github.com/o/r/tree/feature/x/src", "feature/x", "feature/x", "src"),
])
def test_github_urls(downloads, url, branch, ref, subdir):
    got = resolve.resolve(url, branch)
    assert downloads[-1] == f"https://codeload.github.com/o/r/tar.gz/{ref}"
    assert os.path.basename(got) == subdir


@pytest.mark.parametrize("url", ["https://github.com/o/r/tree/dev/..%2f..", "https://example.com/o/r"])
def test_bad_urls_are_rejected(downloads, url):
    with pytest.raises((ValueError, FileNotFoundError)):
        resolve.resolve(url)


def test_work_dir_is_under_home():
    env_home = os.path.expanduser("~")
    assert resolve.WORK_DIR == os.path.join(env_home, "code-search-workspace")
