"""Offline tests for the text-search tiers of searching-codebases.

Run: python -m pytest searching-codebases/tests/test_search.py
"""

import contextlib
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import lsp_refs


def make_repo(root: Path) -> Path:
    """A repo large enough (>= 20 files) to take the indexed path."""
    root.mkdir(parents=True, exist_ok=True)
    for i in range(25):
        (root / f"f{i}.py").write_text(f"def filler_{i}():\n    return {i}\n")
    (root / "main.py").write_text(
        'def handle_error(x):\n    return "naïve 日本語 1234"\n\nHELLO = handle_error(1)\n',
        encoding="utf-8",
    )
    return root


def run(*args) -> str:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run([sys.executable, str(SCRIPTS / "search.py"), *map(str, args)],
                       capture_output=True, text=True, env=env, timeout=120)
    assert p.returncode == 0, p.stderr
    return p.stdout


@pytest.mark.parametrize("query", ["日本語", "naïve"])
def test_non_ascii_query_on_indexed_repo(tmp_path, query):
    assert "main.py:2" in run(make_repo(tmp_path / "r"), query, "--regex")


@pytest.mark.parametrize("query", ["(?i)hello = ", "(?i:hello) = "])
def test_case_insensitive_flag_on_indexed_repo(tmp_path, query):
    assert "main.py:4" in run(make_repo(tmp_path / "r"), query)


def test_alternation_with_unindexable_branch(tmp_path):
    out = run(make_repo(tmp_path / "r"), r"filler_3\b|\d{4}")
    assert "main.py:2" in out and "f3.py:1" in out


def test_pattern_python_cannot_parse_is_not_prefiltered(tmp_path):
    assert "f7.py:2" in run(make_repo(tmp_path / "r"), r"\p{Greek}|return 7$")


def test_repo_under_a_directory_named_like_a_skip_dir(tmp_path):
    assert "main.py:1" in run(make_repo(tmp_path / "build" / "proj"), "handle_error")


@pytest.mark.parametrize("big", [True, False])
def test_invalid_regex_is_searched_literally(tmp_path, big):
    root = make_repo(tmp_path / "r") if big else tmp_path
    if not big:
        (root / "main.py").write_text("handle_error(1)\n")
    assert "main.py:" in run(root, "handle_error(")


def test_semantic_search_on_a_single_chunk(tmp_path):
    (tmp_path / "a b.py").write_text("def only_one():\n    return 1\n")
    assert "a b.py:1" in run(tmp_path, "only_one", "--semantic")


def test_semantic_expand_returns_bodies(tmp_path):
    (tmp_path / "a.py").write_text("def only_one():\n    return 4242\n")
    assert "return 4242" in run(tmp_path, "only_one", "--semantic", "--expand")


def test_regex_expand_prints_the_function_body(tmp_path):
    (tmp_path / "a.py").write_text("def only_one():\n    return 4242\n")
    assert "return 4242" in run(tmp_path, "only_one", "--expand")


def test_code_rag_cli_on_empty_repo(tmp_path):
    p = subprocess.run([sys.executable, str(SCRIPTS / "code_rag.py"), "search", str(tmp_path), "x"],
                       capture_output=True, text=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert p.returncode == 0, p.stderr


def test_def_anchors_every_definition_past_the_occurrence_cap(tmp_path, monkeypatch):
    """A second binding whose uses fall past the 40-occurrence cap still shows."""
    occurrences = [lsp_refs.Site("a.py", i, 1) for i in range(1, 41)]
    defs = [lsp_refs.Site("a.py", 1, 1), lsp_refs.Site("z.py", 1, 5)]

    class Client:
        def open_all(self, *files):
            pass

        def wait_for_index(self, timeout):
            return True

        def definition(self, file, line, char):
            return [SimpleNamespace(path=file, start_line=0, start_char=0)]

    fake = SimpleNamespace(
        Position=SimpleNamespace(from_one_based=lambda l, c: SimpleNamespace(line=l - 1, character=c - 1)),
        ensure_pyright=lambda install: None,
        BootstrapError=RuntimeError,
        LSPClient=lambda root: contextlib.nullcontext(Client()),
    )
    monkeypatch.setattr(lsp_refs, "_import_lsp_client", lambda: fake)
    monkeypatch.setattr(lsp_refs, "definition_sites", lambda r, s: defs)
    monkeypatch.setattr(lsp_refs, "occurrence_sites", lambda r, s: occurrences)
    result = lsp_refs.lsp_query(str(tmp_path), "f", op="definition")
    assert {loc.path for loc in result["results"][0]["locations"]} == {"a.py", "z.py"}


def test_skip_adds_to_the_default_skip_dirs(tmp_path):
    root = make_repo(tmp_path / "r")
    for d in ("node_modules", "docs"):
        (root / d).mkdir()
        (root / d / "x.py").write_text("handle_error(2)\n")
    out = run(root, "handle_error", "--skip", "docs")
    assert "main.py:1" in out
    assert "node_modules" not in out and "docs" not in out
