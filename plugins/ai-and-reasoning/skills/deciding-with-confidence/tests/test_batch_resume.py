"""Resuming `batch` must not treat items without an id as one already-answered item."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import decide  # noqa: E402


def test_resume_runs_unanswered_items_that_have_no_id(tmp_path, monkeypatch):
    calls, down = [], ["b"]

    def fake(req, **kw):
        calls.append(req["input"])
        return None if req["input"] in down else {"answers": []}

    monkeypatch.setattr(decide, "decide", fake)
    monkeypatch.setattr(decide, "pick_transport", lambda name: None)
    items, out = tmp_path / "items.jsonl", tmp_path / "out.jsonl"
    items.write_text("".join(json.dumps({"input": x}) + "\n" for x in "ab"))
    args = ["batch", str(items), "--out", str(out), "-k", "1"]
    assert decide.main(args) == 1  # b fails
    calls.clear()
    down.clear()
    assert decide.main(args) == 0
    assert calls == ["b"]
