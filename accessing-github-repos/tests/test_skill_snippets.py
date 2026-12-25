"""Run the SKILL.md helper functions with urlopen stubbed; no network."""
import io
import json
import re
import urllib.request
from pathlib import Path

import pytest

TEXT = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(encoding="utf-8")


@pytest.fixture
def ns(monkeypatch):
    env = {}
    for block in re.findall(r"```python\n(.*?)```", TEXT, re.S):
        if "# Usage:" in block:
            block = block.split("# Usage:")[0]
        exec(block, env)
    seen = []

    def fake(req, *a, **k):
        url = getattr(req, "full_url", req)
        url.encode("ascii")  # http.client rejects non-ASCII and spaces
        assert " " not in url, url
        seen.append(url)
        return io.BytesIO(json.dumps({"content": "aGk=", "sha": "s"}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    env["seen"] = seen
    return env


@pytest.mark.parametrize("path", ["docs/my file.md", "docs/résumé#1?.md"])
def test_paths_are_url_encoded(ns, path):
    ns["fetch_file"]("o", "r", path, token="t")
    ns["fetch_file"]("o", "r", path)
    ns["push_file"]("o", "r", path, "hi", "m", "t")
    ns["get_file_sha"]("o", "r", path, "t")
    assert len(ns["seen"]) == 4
    assert all("/docs/" in u and "#" not in u for u in ns["seen"])
