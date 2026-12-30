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
    sent = []

    def fake(req, *a, **k):
        url = getattr(req, "full_url", req)
        url.encode("ascii")  # http.client rejects non-ASCII and spaces
        assert " " not in url, url
        seen.append(url)
        sent.append(req)
        if hasattr(req, "headers") and "raw" in (req.get_header("Accept") or ""):
            return io.BytesIO(b"hi")
        return io.BytesIO(json.dumps({"content": "aGk=", "sha": "s"}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    env["seen"] = seen
    env["sent"] = sent
    return env


@pytest.mark.parametrize("path", ["docs/my file.md", "docs/résumé#1?.md"])
def test_paths_are_url_encoded(ns, path):
    ns["fetch_file"]("o", "r", path, token="t")
    ns["fetch_file"]("o", "r", path)
    ns["push_file"]("o", "r", path, "hi", "m", "t")
    ns["get_file_sha"]("o", "r", path, "t")
    assert len(ns["seen"]) == 4
    assert all("/docs/" in u and "#" not in u for u in ns["seen"])


def test_push_file_targets_the_given_branch(ns):
    ns["push_file"]("o", "r", "f", "hi", "m", "t", sha="s", branch="dev")
    assert json.loads(ns["sent"][-1].data)["branch"] == "dev"


def test_fetch_file_with_token_asks_for_raw_bytes(ns):
    assert ns["fetch_file"]("o", "r", "big", token="t") == "hi"
    assert ns["sent"][-1].get_header("Accept") == "application/vnd.github.raw+json"
