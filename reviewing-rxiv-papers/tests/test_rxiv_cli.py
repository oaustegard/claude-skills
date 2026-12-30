"""Offline tests for scripts/rxiv.py. Each asserts a claim the skill relies on."""
import copy
import importlib.util
import io
import json
import os
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rxiv", os.path.join(HERE, "..", "scripts", "rxiv.py"))
rxiv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rxiv)

PAPER = """# 1. Setup

For $a=(a_1,\\ldots,a_n)$ we **define** the sum $S_k(v)$.

**Theorem 1.** Every tour obeys $S_k \\le T_k$ for all $k$.

Later, every tour obeys the bound again. Later, every tour obeys the bound once more.
"""
UC = "at://did:plc:aaa/com.minomobi.rxiv.version/demo-v1"


@pytest.fixture
def work():
    d = tempfile.mkdtemp()
    ver = {"uri": UC, "cid": "bafyrei-test",
           "value": {"paper": "at://did:plc:aaa/com.minomobi.rxiv.paper/demo",
                     "source": {"format": "pandoc-markdown", "entry": "paper.md",
                                "files": [{"path": "paper.md", "mimeType": "text/markdown",
                                           "role": "document", "text": PAPER},
                                          {"path": "fig.png", "mimeType": "image/png", "role": "figure",
                                           "blob": {"ref": {"$link": "bafkrei-x"}}}]}}}
    with open(os.path.join(d, "version.json"), "w") as f:
        json.dump(ver, f)
    with open(os.path.join(d, "paper.md"), "w") as f:
        f.write(PAPER)
    return d


def good():
    return {
        "$type": rxiv.REVIEW_NSID,
        "subject": {"uri": UC, "cid": "bafyrei-test"},
        "paper": "at://did:plc:aaa/com.minomobi.rxiv.paper/demo",
        "kind": "review", "verdict": "accept",
        "reviewer": {"name": "Muninn", "kind": "agent", "model": "m", "tool": "t",
                     "operator": "did:plc:bbb"},
        "scope": {"covered": ["math"], "notCovered": ["rerun"], "files": ["paper.md"], "method": "by hand"},
        "checks": [{"id": "C01", "claim": "Theorem 1", "status": "holds", "how": "by hand",
                    "target": {"file": "paper.md", "exact": "Every tour obeys $S_k \\le T_k$ for all $k$."}}],
        "findings": [{"id": "F01", "severity": "minor", "text": "t",
                      "target": {"exact": "we define the sum"}}],
        "body": "Holds.", "createdAt": "2026-12-14T00:00:00.000Z"}


def run(work, rec):
    with open(os.path.join(work, "review.json"), "w") as f:
        json.dump(rec, f)
    return rxiv.validate(work)


def test_good_review_has_no_errors(work):
    errs, warns, _ = run(work, good())
    assert errs == [] and warns == []


def test_raw_cid_of_empty_blob_matches_known_address():
    # the address every IPFS/PDS tool gives the empty raw block
    assert rxiv.raw_cid(b"") == "bafkreihdwdcefgh4dqkjv67uzcmw7ojee6xedzdetojuzjevtenxquvyku"


def test_unplaced_quote_is_an_error(work):
    r = good()
    r["findings"][0]["target"]["exact"] = "words the paper never says"
    errs, _, _ = run(work, r)
    assert any("not found in paper.md" in e for e in errs)


def test_quote_matches_with_markdown_marks_dropped(work):
    # source says **define**; the quote drops the marks, as the spec reads it
    errs, _, _ = run(work, good())
    assert not any("findings[0]" in e for e in errs)


def test_repeated_quote_needs_prefix_or_suffix(work):
    r = good()
    r["findings"][0]["target"] = {"exact": "every tour obeys the bound"}
    _, warns, _ = run(work, r)
    assert any("occurs 2 times" in w for w in warns)
    r["findings"][0]["target"]["suffix"] = "once more"
    errs, warns, _ = run(work, r)
    assert not any("occurs" in w for w in warns) and errs == []


def test_two_notes_on_one_span_warn(work):
    r = good()
    r["findings"][0]["target"] = copy.deepcopy(r["checks"][0]["target"])
    errs, warns, _ = run(work, r)
    assert errs == [] and any("same quote as checks[0]" in w for w in warns)


def test_todo_placeholder_blocks(work):
    r = good()
    r["body"] = "TODO"
    errs, _, _ = run(work, r)
    assert any("placeholder TODO" in e for e in errs)


def test_agent_without_operator_is_an_error(work):
    r = good()
    del r["reviewer"]["operator"]
    errs, _, _ = run(work, r)
    assert any("reviewer.operator" in e for e in errs)


def test_subject_must_match_fetched_version(work):
    r = good()
    r["subject"]["cid"] = "bafyrei-other"
    errs, _, _ = run(work, r)
    assert any(e.startswith("subject:") for e in errs)


def test_limits_come_from_the_lexicon(work):
    r = good()
    r["findings"][0]["text"] = "x" * 2001  # maxGraphemes 2000
    r["body"] = "y" * 20001                # maxGraphemes 20000
    errs, _, _ = run(work, r)
    assert any("findings[0].text" in e for e in errs)
    assert any("$.body" in e for e in errs)


def test_byte_limit_is_counted_in_bytes_not_characters(work):
    r = good()
    r["checks"][0]["how"] = "é" * 700  # 700 chars, 1400 bytes: under both limits
    assert run(work, r)[0] == []
    r["checks"][0]["how"] = "é" * 900  # 900 chars > maxGraphemes 800
    assert any("checks[0].how" in e for e in run(work, r)[0])


def test_dangling_finding_reference_and_duplicate_ids(work):
    r = good()
    r["checks"][0]["finding"] = "F99"
    r["findings"].append(copy.deepcopy(r["findings"][0]))
    errs, _, _ = run(work, r)
    assert any("names no finding" in e for e in errs)
    assert any("duplicate ids" in e for e in errs)


def test_response_needs_respondsTo(work):
    r = good()
    r["kind"] = "response"
    assert any("respondsTo" in e for e in run(work, r)[0])


def test_target_on_blob_file_is_an_error(work):
    r = good()
    r["findings"][0]["target"] = {"file": "fig.png", "exact": "x"}
    assert any("is a blob" in e for e in run(work, r)[0])


def test_unknown_verdict_warns_but_does_not_block(work):
    r = good()
    r["verdict"] = "strong-accept"
    errs, warns, _ = run(work, r)
    assert errs == [] and any("strong-accept" in w for w in warns)


@pytest.mark.parametrize("target,want", [
    ("https://rxiv.mino.mobi/h.example/slug/v2/", ("h.example", "slug", 2)),
    ("h.example/slug", ("h.example", "slug", None)),
    ("at://did:plc:aaa/com.minomobi.rxiv.version/my-paper-v3", ("did:plc:aaa", "my-paper", 3)),
    ("at://did:plc:aaa/com.minomobi.rxiv.paper/my-paper", ("did:plc:aaa", "my-paper", None)),
])
def test_parse_target(target, want):
    assert rxiv.parse_target(target) == want


def test_parse_target_rejects_other_collections():
    with pytest.raises(rxiv.RxivError):
        rxiv.parse_target("at://did:plc:aaa/app.bsky.feed.post/3k")


def test_record_paths_cannot_escape_the_directory():
    with pytest.raises(rxiv.RxivError):
        rxiv.safe_path("/tmp/x", "../etc/passwd")
    with pytest.raises(rxiv.RxivError):
        rxiv.safe_path("/tmp/x", "/etc/passwd")


def test_publish_refuses_when_validation_fails(work, capsys):
    r = good()
    r["body"] = "TODO"
    with open(os.path.join(work, "review.json"), "w") as f:
        json.dump(r, f)
    assert rxiv.main(["publish", work, "--yes"]) == 1
    assert not os.path.exists(os.path.join(work, "published.json"))


def as_blob(work, path="paper.md"):
    """Rewrite version.json so `path` is stored as a blob, as published papers store it."""
    p = os.path.join(work, "version.json")
    with open(p) as f:
        ver = json.load(f)
    for fl in ver["value"]["source"]["files"]:
        if fl["path"] == path and "text" in fl:
            del fl["text"]
            fl["blob"] = {"ref": {"$link": rxiv.raw_cid(PAPER.encode())}}
    with open(p, "w") as f:
        json.dump(ver, f)
    return ver


def test_quotes_are_grounded_in_a_document_stored_as_a_blob(work):
    as_blob(work)
    assert run(work, good())[0] == []
    r = good()
    r["findings"][0]["target"] = {"exact": "words the paper never says"}
    assert any("not found in paper.md" in e for e in run(work, r)[0])


def test_no_blobs_still_downloads_the_documents(work, monkeypatch):
    ver = as_blob(work)
    fetched = []
    monkeypatch.setattr(rxiv, "locate", lambda t: dict(ver, did="did:plc:aaa", pds="https://pds.invalid"))
    monkeypatch.setattr(rxiv, "http", lambda url, **k: fetched.append(url) or PAPER.encode())
    out = os.path.join(work, "out")
    assert rxiv.main(["fetch", "h/demo", "--out", out, "--no-blobs"]) == 0
    assert os.path.exists(os.path.join(out, "paper.md"))
    assert not os.path.exists(os.path.join(out, "fig.png")) and len(fetched) == 1


def test_reviews_lists_records_that_break_the_lexicon(monkeypatch, capsys):
    # the PDS does not check this lexicon, so anyone's record may lack required fields
    values = {"a": {"checks": [{"claim": "c"}, "text"], "respondsTo": "x"},
              "b": {"subject": "x", "reviewer": "me", "scope": [], "kind": "review", "createdAt": 5},
              "c": {"subject": {"uri": UC}, "kind": "audit"}}
    monkeypatch.setattr(rxiv, "locate", lambda t: {"uri": UC, "paper_uri": "at://did:plc:aaa/p/demo"})
    monkeypatch.setattr(rxiv, "constellation_links",
                        lambda t, p: [{"did": "did:plc:ccc", "rkey": k} for k in values])
    monkeypatch.setattr(rxiv, "pds_of", lambda did: "https://pds.invalid")
    monkeypatch.setattr(rxiv, "get_record",
                        lambda pds, did, coll, rkey: {"uri": f"at://{did}/{coll}/{rkey}", "value": values[rkey]})
    assert rxiv.main(["reviews", "h/demo"]) == 0
    out = capsys.readouterr().out
    assert all(f"com.minomobi.rxiv.review/{k}" in out for k in values) and "audit" in out


@pytest.mark.parametrize("body", ["", "{not json"])
def test_unparseable_review_json_exits_2(work, body):
    with open(os.path.join(work, "review.json"), "w") as f:
        f.write(body)
    assert rxiv.main(["validate", work]) == 2


@pytest.mark.parametrize("field,value", [("checks", ["x"]), ("findings", {"id": "F01"}),
                                         ("subject", "at://x"), ("reviewer", "me"), ("scope", [])])
def test_wrongly_shaped_review_is_reported_not_raised(work, field, value):
    r = good()
    r[field] = value
    assert any("expected" in e for e in run(work, r)[0])


def test_reader_url_without_scheme_names_the_handle():
    for t in ("rxiv.mino.mobi/a.example/demo/v2/", "https://rxiv.mino.mobi/a.example/demo/v2/"):
        assert rxiv.parse_target(t) == ("a.example", "demo", 2)


def test_non_json_reply_is_an_rxiv_error(monkeypatch):
    monkeypatch.setattr(rxiv.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"<html>oops</html>"))
    with pytest.raises(rxiv.RxivError, match="not JSON"):
        rxiv.http("https://example.invalid/x?y=1")
