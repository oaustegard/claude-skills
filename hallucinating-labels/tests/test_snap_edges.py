"""Edge inputs to the snap CLI: blank lines, empty files, a BOM."""
import json, subprocess, sys
from pathlib import Path

SNAP = Path(__file__).resolve().parent.parent / "scripts" / "snap.py"


def _snap(tmp, vocab, labels):
    (tmp / "v.txt").write_text(vocab, encoding="utf-8")
    (tmp / "l.txt").write_text(labels, encoding="utf-8")
    for args in (["build", "--vocab", "v.txt", "--out", "i.pkl"],
                 ["snap", "--index", "i.pkl", "--labels", "l.txt"]):
        out = subprocess.run([sys.executable, "-B", str(SNAP), *args], cwd=tmp,
                             check=True, capture_output=True, encoding="utf-8")
    return json.loads(out.stdout)


VOCAB = "Coffee Tables\nThrow Pillows\n"


def test_dropped_item_is_null_not_the_first_label(tmp_path):
    got = _snap(tmp_path, VOCAB, "\nThrow Pillow\nzzzz\n")
    assert [g["label"] for g in got] == [None, "Throw Pillows", None]


def test_empty_labels_file_gives_empty_list(tmp_path):
    assert _snap(tmp_path, VOCAB, "") == []


def test_bom_is_not_part_of_the_first_label(tmp_path):
    got = _snap(tmp_path, "\ufeff" + VOCAB, "Coffee Table\n")
    assert got[0]["label"] == "Coffee Tables"
