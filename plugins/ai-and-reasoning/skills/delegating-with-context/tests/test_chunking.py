import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import chunking  # noqa: E402


def test_non_object_json_lines_are_skipped(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('[1]\n"x"\n3\nnull\n{"type": "user", "message": {"content": "hi"}}\n')
    chunks, _ = chunking.chunk_transcript(str(p))
    assert [c["text"] for c in chunks] == ["hi"]
