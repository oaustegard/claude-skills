"""_put_file must send a URL that http.client accepts; urlopen is mocked."""
import importlib.util
import io
import json
import sys
from pathlib import Path
from urllib import error, parse

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / "flowing" / "scripts"))
_spec = importlib.util.spec_from_file_location("opening_prs_encoding", ROOT / "scripts" / "opening_prs.py")
op = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(op)


@pytest.mark.parametrize("path", ["docs/my file.md", "docs/é.md", "a#b?.md"])
def test_put_file_encodes_path(monkeypatch, path):
    monkeypatch.setenv("GH_TOKEN", "test-token")
    seen = []

    def urlopen(req):
        url = req.full_url
        assert url.isascii() and " " not in url
        seen.append((req.get_method(), parse.unquote(parse.urlsplit(url).path)))
        if req.get_method() == "GET":
            raise error.HTTPError(url, 404, "nf", {}, io.BytesIO())
        return io.BytesIO(json.dumps({}).encode())

    monkeypatch.setattr(op.urllib.request, "urlopen", urlopen)
    op._put_file("o/r", "feat/x", path, "c")
    expected = f"/repos/o/r/contents/{path}"
    assert seen == [("GET", expected), ("PUT", expected)]
