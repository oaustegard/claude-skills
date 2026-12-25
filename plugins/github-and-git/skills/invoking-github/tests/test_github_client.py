"""github_client against a mocked urlopen; nothing reaches GitHub."""
import base64
import importlib.util
import io
import json
from pathlib import Path
from urllib import error, parse

import pytest

_spec = importlib.util.spec_from_file_location(
    "github_client_under_test", Path(__file__).resolve().parent.parent / "scripts" / "github_client.py")
gc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gc)


def _b64(text):
    return base64.b64encode(text.encode()).decode()


@pytest.fixture
def api(monkeypatch):
    """routes: {(method, path): payload}; anything else is a 404."""
    monkeypatch.setenv("GH_TOKEN", "test-token")
    routes, calls = {}, []

    def urlopen(req):
        url = req.full_url
        url.encode("ascii")  # http.client rejects these two for real requests
        assert " " not in url, "URL contains a space"
        path = parse.unquote(parse.urlsplit(url).path)
        calls.append((req.get_method(), path))
        key = (req.get_method(), path)
        if key not in routes:
            raise error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b'{"message":"Not Found"}'))
        return io.BytesIO(json.dumps(routes[key]).encode())

    monkeypatch.setattr(gc.request, "urlopen", urlopen)
    return routes, calls


@pytest.mark.parametrize("path", ["my notes.md", "docs/résumé.md", "a#b.txt"])
def test_read_and_commit_paths_needing_encoding(api, path):
    routes, _ = api
    url = f"/repos/o/r/contents/{path}"
    routes["GET", url] = {"type": "file", "content": _b64("hi"), "encoding": "base64", "sha": "s"}
    routes["PUT", url] = {"commit": {"sha": "c"}}
    assert gc.read_file("o/r", path) == "hi"
    assert gc.commit_file("o/r", path, "new", "main", "m")["commit_sha"] == "c"


def test_missing_branch_is_created_despite_prefix_match(api):
    routes, calls = api
    # GitHub's git/refs/ endpoint answers a prefix match with a list
    routes["GET", "/repos/o/r/git/refs/heads/devlog"] = [{"ref": "refs/heads/devlog-1"}]
    routes["GET", "/repos/o/r/git/ref/heads/main"] = {"object": {"sha": "m"}}
    routes["GET", "/repos/o/r/git/refs/heads/main"] = {"object": {"sha": "m"}}
    routes["POST", "/repos/o/r/git/refs"] = {}
    gc._ensure_branch_exists("o/r", "devlog", "main")
    assert ("POST", "/repos/o/r/git/refs") in calls


def test_read_directory_raises_api_error(api):
    api[0]["GET", "/repos/o/r/contents/src"] = [{"type": "file", "name": "a"}]
    with pytest.raises(gc.GitHubAPIError, match="not a file"):
        gc.read_file("o/r", "src")


def test_read_file_over_1mb(api):
    routes, _ = api
    routes["GET", "/repos/o/r/contents/big.txt"] = {
        "type": "file", "content": "", "encoding": "none", "sha": "b1"}
    routes["GET", "/repos/o/r/git/blobs/b1"] = {"content": _b64("big"), "encoding": "base64"}
    assert gc.read_file("o/r", "big.txt") == "big"
