"""JSON may hold U+2028, U+2029 and U+0085 raw inside a string; only newline ends a JSONL record."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decide  # noqa: E402

TEXT = "première\u2028seconde\u2029tierce\u0085fin"


def write(path, rec):
    path.write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")


def test_jsonl_requests(tmp_path):
    write(tmp_path / "r.jsonl", {"id": "a", "input": TEXT})
    assert decide._jsonl(str(tmp_path / "r.jsonl")) == [{"id": "a", "input": TEXT}]


def test_transcript_keeps_the_message(tmp_path):
    write(tmp_path / "s.jsonl", {"type": "user", "message": {"content": TEXT}})
    assert TEXT in decide.transcript_text({"path": str(tmp_path / "s.jsonl")})
