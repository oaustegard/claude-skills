"""Offline tests for semantic_grep.py; embedding calls are stubbed."""
import importlib.util
import sys
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "semantic_grep_under_test", Path(__file__).parent.parent / "scripts" / "semantic_grep.py")
sg = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = sg
spec.loader.exec_module(sg)


def test_line_numbers_match_grep_across_form_feeds(tmp_path):
    f = tmp_path / "my n\u00f6tes.txt"
    f.write_text("one\n\ftwo\u2028still two\n\nthree\n", encoding="utf-8")
    assert [c.line for c in sg.load_corpus(f, granularity="line")] == [1, 2, 4]
    assert [c.line for c in sg.load_corpus(f)] == [1, 4]


def test_top_k_zero_returns_nothing(monkeypatch):
    monkeypatch.setattr(sg, "_embed_one", lambda *a, **k: np.ones(2))
    monkeypatch.setattr(sg, "embed_batch", lambda t, *a, **k: np.ones((len(t), 2)))
    assert sg.semantic_grep("q", [sg.Chunk("p", 1, "x")], top_k=0) == []
