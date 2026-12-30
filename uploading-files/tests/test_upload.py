"""Offline tests for upload.py; the GitHub API and downloads are stubbed."""
import importlib.util
import io
import re
import urllib.request
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "upload_under_test", Path(__file__).parent.parent / "scripts" / "upload.py")
upload = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upload)


@pytest.mark.parametrize("name", ["my report.pdf", "r\u00e9sum\u00e9.txt", "a#1?.csv"])
def test_fetch_quotes_filename_in_url(monkeypatch, tmp_path, name):
    urls = []

    def fake_urlopen(req):
        url = req.full_url
        # what http.client enforces on a request line
        url.encode("ascii")
        assert not re.search(r"[\s#?]", url), url
        urls.append(url)
        return io.BytesIO(b"data")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GH_TOKEN", "fake")
    monkeypatch.setattr(upload, "_origin_repo", lambda: ("o", "r"))
    monkeypatch.setattr(upload, "_branch_name", lambda: "upload-x")
    monkeypatch.setattr(upload, "_branch_exists", lambda *a: True)
    monkeypatch.setattr(upload, "_default_branch", lambda *a: "main")
    monkeypatch.setattr(upload, "_api", lambda *a: {"files": [{"filename": "d/" + name, "status": "added"}]})
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert upload.cmd_fetch() == 0
    assert (tmp_path / ".uploads" / name).read_bytes() == b"data"
    assert "/upload-x/d/" in urls[0]


def test_session_id_from_transcript_dir(monkeypatch, tmp_path):
    for var in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_SESSION_ID"):
        monkeypatch.delenv(var, raising=False)
    cwd = tmp_path / "my_repo.v2"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("HOME", str(tmp_path))
    # Claude Code names the project dir by turning every non-alphanumeric into "-"
    proj = tmp_path / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve()))
    proj.mkdir(parents=True)
    (proj / "abcd-1234.jsonl").write_text("{}")
    assert upload._session_id() == "abcd-1234"


@pytest.mark.parametrize("url", [
    "https://github.com/o/r.git/",
    "git@github.com:o/r.git/",
    "http://local_proxy@127.0.0.1:1/git/o/r.git/",
    "https://github.com/o/r.git",
])
def test_origin_repo_strips_git_suffix(monkeypatch, url):
    monkeypatch.setattr(upload.subprocess, "check_output", lambda *a, **k: url + "\n")
    assert upload._origin_repo() == ("o", "r")


@pytest.mark.parametrize("count,warns", [(299, False), (300, True)])
def test_fetch_says_when_compare_list_is_capped(monkeypatch, tmp_path, capsys, count, warns):
    files = [{"filename": f"f{i}", "status": "added"} for i in range(count)]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GH_TOKEN", "fake")
    monkeypatch.setattr(upload, "_origin_repo", lambda: ("o", "r"))
    monkeypatch.setattr(upload, "_branch_name", lambda: "upload-x")
    monkeypatch.setattr(upload, "_branch_exists", lambda *a: True)
    monkeypatch.setattr(upload, "_default_branch", lambda *a: "main")
    monkeypatch.setattr(upload, "_api", lambda *a: {"files": files})
    monkeypatch.setattr(urllib.request, "urlopen", lambda req: io.BytesIO(b"d"))
    assert upload.cmd_fetch() == 0
    assert ("300-file" in capsys.readouterr().out) is warns
