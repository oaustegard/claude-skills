"""Regression tests; the LLM layer is mocked, no network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import assembler
import orchestrate as orch


def test_custom_skills_are_offered_to_the_planner(monkeypatch):
    seen = {}

    def fake_json(prompt, system="", **kw):
        seen["system"] = system
        return {"subtasks": [{"task": "t", "skill": "self", "answer": "a"}]}

    monkeypatch.setattr(orch, "call_claude_json", fake_json)
    orch.orchestrate("ctx", "review", skills={
        "code_review": {"description": "Review code for bugs", "system_prompt": "x"}})
    assert "- code_review: Review code for bugs" in seen["system"]
    assert "- critique:" in seen["system"]
    assert "- remember:" in seen["system"]


def test_hash_comment_in_code_fence_does_not_end_section():
    ctx = "## Setup\nrun:\n```bash\n# install\npip install x\n```\nafter\n## Other\nno"
    out = assembler.extract_sections(ctx, ["Setup"])
    assert "pip install x" in out and "after" in out
    assert "no" not in out.split("\n")


def test_heading_inside_code_fence_is_not_a_section():
    ctx = "## A\n~~~\n## B\n~~~\n## B\nreal"
    assert assembler.extract_sections(ctx, ["B"]) == "## B\nreal"
