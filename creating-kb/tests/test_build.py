"""build_lexkb.js regressions; needs node, no network."""
import json
import subprocess
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "scripts" / "build_lexkb.js"


def build(tmp_path):
    src = tmp_path / "co rpus"
    src.mkdir()
    (src / "a.html").write_text(
        "<title>Caf&eacute; &amp; Co</title><p>R&amp;D caf&eacute; &#233;t&#xE9; &Uuml;ber &bogus; and here is plenty of long enough filler text.</p>",
        encoding="utf-8")
    out = tmp_path / "kb"
    subprocess.run(["node", str(BUILD), str(src), "--out", str(out), "--name", "my-kb"],
                   check=True, capture_output=True)
    return out


def test_html_entities_are_decoded(tmp_path):
    chunk = json.loads((build(tmp_path) / "chunks.jsonl").read_text(encoding="utf-8"))
    assert chunk["meta"]["title"] == "Café & Co"
    assert "R&D café été Über" in chunk["text"]


def test_bundle_skill_takes_the_kb_name(tmp_path):
    md = (build(tmp_path) / "SKILL.md").read_text(encoding="utf-8")
    assert "\nname: my-kb\n" in md
