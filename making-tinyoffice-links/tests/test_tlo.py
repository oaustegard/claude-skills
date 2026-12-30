import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import tlo  # noqa: E402


def test_read_percent_encoded_fragment():
    url = tlo.build_packed("deck", "## Hi")
    base, frag = url.split("#")
    mangled = base + "#" + frag.replace("/", "%2F")
    assert tlo.read(mangled) == ("deck", {"doc": "## Hi"})


def test_read_empty_payload_is_a_message():
    r = subprocess.run([sys.executable, str(SCRIPTS / "tlo.py"), "read",
                        "https://tinylittleoffice.com/deck/#/v1/deck/"], capture_output=True, text=True)
    assert r.returncode == 2 and "cannot read this link" in r.stderr


@pytest.mark.parametrize("doc", ["---\ntitle: x\n--- \nbody", "---\nbody"])
def test_with_head_on_uneven_front_matter(doc):
    out = tlo.with_head(doc, by="Me")
    assert tlo.head(out)[0]["by"] == "Me"
    assert out.endswith("body")


def test_file_with_bom_keeps_one_head(tmp_path):
    f = tmp_path / "bom.tlo"
    f.write_text("---\ntitle: x\n---\n", encoding="utf-8-sig")
    assert tlo.source(str(f)).startswith("---")


def test_connection_attributes_are_not_part_of_the_name():
    assert tlo.lint("diagram", "- Ann\n- Bob\n~ Ann -> Bob {color=red}") == []


def test_lint_rejects_unknown_app():
    with pytest.raises(SystemExit):
        tlo.lint("bogus", "x")


@pytest.mark.parametrize("cmd", ["lint", "link"])
def test_missing_input_file_is_one_line_and_exit_2(tmp_path, cmd):
    r = subprocess.run([sys.executable, str(SCRIPTS / "tlo.py"), cmd, "deck", str(tmp_path / "nope.tlo")],
                       capture_output=True, text=True)
    assert r.returncode == 2
    assert len(r.stderr.strip().splitlines()) == 1 and "nope.tlo" in r.stderr
