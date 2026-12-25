"""Runs cheatsheet recipes against a real mq; skipped when mq is not installed."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SHEET = (Path(__file__).resolve().parent.parent / "references" / "cheatsheet.md").read_text(
    encoding="utf-8"
)

pytestmark = pytest.mark.skipif(shutil.which("mq") is None, reason="mq not installed")


def _mq(query, text):
    return subprocess.run(
        ["mq", query], input=text, capture_output=True, text=True, encoding="utf-8"
    )


def test_toc_recipe_builds_github_anchors():
    query = re.search(r"# Table-of-contents.*?\nmq '(.*?)' file\.md", SHEET, re.S).group(1)

    out = _mq(query, "# Hello, World: a (test)\n\n## Ünï é & co_x-y.\n").stdout

    assert "](#hello-world-a-test)" in out
    assert "](#ünï-é--co_x-y)" in out


def test_listed_selectors_exist():
    block = re.search(r"## Selectors.*?```\n(.*?)```", SHEET, re.S).group(1)
    for selector in re.findall(r"(?:^|  )(\.[a-z_]+)", block, re.M):
        run = _mq(selector, "# a\n\n---\n")
        assert run.returncode == 0, f"{selector}: {run.stderr}"


def test_documented_in_place_edit_changes_the_file(tmp_path):
    query = "nodes | map(increase_header_level)"
    doc = tmp_path / "my doc.md"
    doc.write_text("# Title\n", encoding="utf-8")
    flag = re.search(r"^\| `(-\w)[^`]*` \|[^|\n]*(?:back to|over) the input file", SHEET, re.M)
    assert flag, "cheatsheet names no flag for editing in place"
    args = [flag.group(1)] + ([str(doc)] if flag.group(1) == "-o" else [])

    subprocess.run(["mq", *args, query, str(doc)], check=True, capture_output=True)

    assert doc.read_text(encoding="utf-8").startswith("## Title")
