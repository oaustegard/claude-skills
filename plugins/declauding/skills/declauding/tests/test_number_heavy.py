"""The linter's number-heavy-paragraphs cue (references/work-order.md)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import declaude_lint as L

RECEIPT = ("The run scored 0.705 on Topic, 0.513 against 0.482 on Sentiment, and 0.83, 0.73 "
           "and 0.80 against 0.79, 0.66 and 0.77 on the three yes or no labels this week.")
PLAIN = ("The shared head scores as well as a label with its own head, and it ships once "
         "inside the extension, so each label the head already knows is a small adapter.")
DATED = ("The posts went out on December 3, December 7 and 2026-12-17, and again on "
         "4 January 2027, which is when the readers first saw the change in the feed.")


def test_flags_a_document_of_receipts():
    body = f"{RECEIPT}\n\n{RECEIPT}\n\n{PLAIN}\n\n{RECEIPT}"
    assert L.number_heavy_paragraphs(body) == (3, 4)


def test_leaves_mostly_plain_prose_alone():
    body = f"{RECEIPT}\n\n{PLAIN}\n\n{PLAIN}\n\n{PLAIN}"
    assert L.number_heavy_paragraphs(body) is None


def test_dates_are_not_numbers():
    body = "\n\n".join([DATED] * 4)
    assert L.number_heavy_paragraphs(body) is None


def test_too_few_paragraphs_to_judge():
    assert L.number_heavy_paragraphs("\n\n".join([RECEIPT] * 3)) is None


def test_sample_clean_is_not_flagged():
    text = (HERE / "sample-clean.md").read_text()
    assert not [h for h in L.scan_density(text) if h["match"] == "number-heavy paragraphs"]
