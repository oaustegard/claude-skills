"""The linter's quoted-speech cue (entry 62)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import declaude_lint as L

ASKED = 'Oskar asked: "could you recreate the image in something outlandish, like COBOL?"'
LINKED = 'He [asked Mollick](https://example.com/a.b): "Surely your agent also has access to a video model?"'
SHORT = 'He called it "Bonkers" and wrote "ok maybe not" below.'


def fires(text):
    return any(h["match"] == "quoted-speech density" for h in L.scan_density(text))


def test_three_framed_quotations_fire():
    assert fires("\n\n".join([ASKED, LINKED, ASKED]))


def test_two_do_not():
    assert not fires("\n\n".join([ASKED, LINKED]))


def test_short_quotations_do_not_count():
    assert not fires("\n\n".join([SHORT] * 4))


def test_quotations_without_a_frame_do_not_count():
    assert not fires("\n\n".join(['The button "Keep going until the picture is clean" is below.'] * 4))


def test_sample_clean_is_not_flagged():
    assert not fires((HERE / "sample-clean.md").read_text())
