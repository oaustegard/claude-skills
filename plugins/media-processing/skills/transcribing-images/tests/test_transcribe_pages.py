"""Offline tests for transcribe_pages.py; the model call is stubbed."""

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "transcribe_pages.py"
spec = importlib.util.spec_from_file_location("transcribe_pages", SCRIPT)
tp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tp)


def test_json_output_creates_missing_parent_folder(tmp_path, monkeypatch):
    page = tmp_path / "page.png"
    page.write_bytes(b"not read by the stub")
    out = tmp_path / "new" / "dir" / "out.json"
    monkeypatch.setattr(tp, "_transcribe_vision", lambda *args: "text")
    monkeypatch.setattr(sys, "argv", ["transcribe_pages.py", str(page), "--json", str(out)])
    tp.main()
    assert json.loads(out.read_text())[0]["text"] == "text"
