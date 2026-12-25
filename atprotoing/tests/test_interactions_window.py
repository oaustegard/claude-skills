import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import atproto


def tid(when):
    v = int(when.timestamp() * 1e6) << 10
    out = ""
    for _ in range(13):
        out = atproto.TID_CHARS[v % 32] + out
        v //= 32
    return out


def test_hours_window_leaves_out_future_dated_likes(monkeypatch, tmp_path):
    now = dt.datetime.now(dt.UTC)
    likes = [{"did": "did:plc:ok", "rkey": tid(now - dt.timedelta(hours=1))},
             {"did": "did:plc:future", "rkey": tid(now + dt.timedelta(days=30))}]
    monkeypatch.setattr(atproto, "DB", str(tmp_path / "s.db"))
    monkeypatch.setattr(atproto, "resolve", lambda a, c=None: {"did": "did:plc:me"})
    monkeypatch.setattr(atproto, "records", lambda *a, **k: [{"uri": "at://me/p/1", "value": {}}])
    monkeypatch.setattr(atproto, "links_all", lambda u: {"app.bsky.feed.like": {".subject.uri": {"records": 2}}})
    monkeypatch.setattr(atproto, "links", lambda *a: likes)
    monkeypatch.setattr(atproto, "resolve_many", lambda dids, conn=None: {})
    assert [h["did"] for h in atproto.interactions("me", since_hours=8)] == ["did:plc:ok"]
