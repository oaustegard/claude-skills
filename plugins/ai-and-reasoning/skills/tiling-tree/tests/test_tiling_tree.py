"""Offline tests for tiling_tree.py; every model call is stubbed."""
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def tt(monkeypatch):
    stub = types.ModuleType("claude_client")
    stub.invoke_claude = lambda **kw: '{"evaluations": []}'
    stub.invoke_parallel = lambda prompts, **kw: []
    stub.parse_json_response = json.loads
    monkeypatch.setitem(sys.modules, "claude_client", stub)
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location(
        "tiling_under_test", Path(__file__).parent.parent / "scripts" / "tiling_tree.py")
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


def _split(branches):
    return lambda prompts, **kw: [json.dumps({"split_criterion": "c", "branches": branches})
                                  for _ in prompts]


def test_final_level_branch_marked_non_leaf_is_kept(tt):
    tt.invoke_parallel = _split([{"label": "A", "definition": "a", "is_leaf": False},
                                 {"label": "B", "definition": "b", "is_leaf": True}])
    leaves = tt.collect_leaves(tt.build_tree("p", max_depth=1))
    assert [n.label for n in leaves] == ["A", "B"]


def test_node_with_no_branches_stays_a_leaf(tt):
    tt.invoke_parallel = _split([])
    assert [n.label for n in tt.collect_leaves(tt.build_tree("p", max_depth=2))] == ["p"]


def test_missing_output_directory_is_created(tt, monkeypatch, tmp_path):
    tt.invoke_parallel = _split([{"label": "\u00c9", "definition": "a", "is_leaf": True}])
    out = tmp_path / "no such" / "tree.md"
    monkeypatch.setattr(sys, "argv", ["x", "p", "--depth", "1", "--output", str(out)])
    tt.main()
    assert "\u00c9" in out.read_text(encoding="utf-8")


def test_evaluator_budget_grows_with_leaf_count(tt):
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return '{"evaluations": []}'

    tt.invoke_claude = fake
    tt.evaluate_leaves([tt.Node(f"n{i}", "l", "d", None, 3, is_leaf=True) for i in range(64)],
                       ["impact", "novelty", "feasibility"])
    # one scores object plus a sentence of rationale is about 120 tokens
    assert seen["max_tokens"] >= 64 * 120
