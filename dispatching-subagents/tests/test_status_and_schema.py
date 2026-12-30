import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import headless_fanout as h  # noqa: E402


def test_union_type_in_schema():
    s = {"type": ["string", "null"]}
    assert h.schema_errors(None, s) == []
    assert h.schema_errors("x", s) == []
    assert h.schema_errors(3, s)


def test_status_on_missing_run_dir_is_not_success(tmp_path):
    assert h.main(["status", str(tmp_path / "nope")]) != 0


def test_task_prompt_may_hold_unicode_line_separators(tmp_path):
    task = {"id": "a", "prompt": "première\u2028seconde\u0085fin"}
    f = tmp_path / "tasks.jsonl"
    f.write_text(json.dumps(task, ensure_ascii=False) + "\n", encoding="utf-8")
    assert h.load_tasks(f) == [task]
