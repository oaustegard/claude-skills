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


def test_small_repo_total_cap_is_reported(tmp_path):
    (tmp_path / "a.py").write_text("needle = 1\n" * 120)
    out = run(tmp_path, "needle")
    assert "100+ matches" in out and "capped at 100" in out


def test_exactly_at_the_cap_is_not_reported_as_capped(tmp_path):
    (tmp_path / "a.py").write_text("needle = 1\n" * 100)
    out = run(tmp_path, "needle")
    assert "100 matches" in out and "capped" not in out


def test_indexed_total_cap_is_reported(tmp_path):
    root = make_repo(tmp_path / "r")
    for i in range(12):
        (root / f"n{i}.py").write_text("needle = 1\n" * 45)
    out = run(root, "needle")
    assert "500+ matches" in out and "capped at 500" in out


def test_per_file_cap_is_reported(tmp_path):
    root = make_repo(tmp_path / "r")
    (root / "a.py").write_text("needle = 1\n" * 60)
    out = run(root, "needle")
    assert "50+ matches" in out and "50 per file" in out


def test_exactly_50_in_one_file_is_not_capped(tmp_path):
    root = make_repo(tmp_path / "r")
    (root / "a.py").write_text("needle = 1\n" * 50)
    assert "capped" not in run(root, "needle")


def test_oversize_files_are_reported_by_indexed_search(tmp_path):
    root = make_repo(tmp_path / "r")
    (root / "big.py").write_text("needle = 1\n" + "#" * 1_000_001)
    out = run(root, "needle")
    assert "big.py" in out and "over 1 MB" in out


@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_benchmark_with_a_semantic_query_prints_results(tmp_path, extra):
    (tmp_path / "a.py").write_text("def only_one():\n    return 1\n")
    assert "a.py" in run(tmp_path, "only_one", "--semantic", "--benchmark", *extra)


@pytest.mark.parametrize("prefix", ['x = "日本語テキスト"; ', 'x = "\U0001F600\U0001F600"; '])
@pytest.mark.parametrize("use_rg", [True, False])
def test_occurrence_columns_are_utf16_units(tmp_path, monkeypatch, prefix, use_rg):
    if not use_rg:
        monkeypatch.setattr(lsp_refs, "_find_ripgrep", lambda: None)
    line = prefix + "helper()"
    (tmp_path / "a.py").write_text(line + "\n", encoding="utf-8")
    (site,) = lsp_refs.occurrence_sites(str(tmp_path), "helper")
    assert site.col - 1 == len(prefix.encode("utf-16-le")) // 2
    assert lsp_refs._col_of(line, "helper") == site.col
