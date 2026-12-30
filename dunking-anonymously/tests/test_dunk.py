import io
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dunk


def post(text, facets=()):
    return {"record": {"text": text, "facets": list(facets)}}


def test_overlapping_redactions_both_apply():
    alt = dunk.alt_text(dunk.spans(post("I love new york city."), ["new york", "york city"]), "")
    assert alt.endswith("I love [redacted].")


def test_redaction_spanning_a_mention_applies():
    facet = {"index": {"byteStart": 4, "byteEnd": 8}, "features": [{"$type": "app.bsky.richtext.facet#mention"}]}
    alt = dunk.alt_text(dunk.spans(post("met @bob at Foo", [facet]), ["met @bob at"]), "")
    assert alt.endswith(": [redacted] Foo")


def test_words_wider_than_the_page_are_broken_not_clipped():
    class Draw:
        def textlength(self, s, font=None):
            return 10 * len(s)

    lines = dunk.wrap(Draw(), [("あ" * 35, False)], None, 100)
    assert all(sum(w for _, _, w in line) <= 100 for line in lines)
    assert "".join(w for line in lines for w, _, _ in line) == "あ" * 35


def test_missing_post_is_reported_not_a_traceback(monkeypatch):
    def boom(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {},
                                     io.BytesIO(b'{"error":"NotFound"}'))

    monkeypatch.setattr(dunk.urllib.request, "urlopen", boom)
    with pytest.raises(SystemExit, match="no post at"):
        dunk.fetch("at://x.test/app.bsky.feed.post/abc")
