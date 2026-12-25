import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bluesky_analyzer as ba


class Resp:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def fake_get(url, params=None, timeout=None):
    if url.endswith("getProfiles"):
        return Resp({"profiles": [{"did": "did:plc:a", "handle": "alice.test",
                                   "displayName": "Alice", "description": "Studies lichens"}]})
    return Resp({"feed": []})


def run(monkeypatch, capsys, *args):
    monkeypatch.setattr(ba.requests, "get", fake_get)
    monkeypatch.setattr(sys, "argv", ["x", *args])
    ba.main()
    return capsys.readouterr()


def test_handles_mode_shows_bio_and_display_name(monkeypatch, capsys):
    out = run(monkeypatch, capsys, "--handles", "alice.test").out
    assert "@alice.test (Alice)\nStudies lichens" in out


def test_trailing_comma_in_exclude_does_not_exclude_everyone(monkeypatch, capsys):
    assert "@alice.test" in run(monkeypatch, capsys, "--handles", "alice.test", "--exclude", "spam,").out


def test_empty_handles_reports_no_accounts(monkeypatch, capsys):
    assert "No accounts to analyze" in run(monkeypatch, capsys, "--handles", "").err


def test_one_bad_handle_does_not_blank_the_other_bios(monkeypatch):
    def get(url, params=None, timeout=None):
        if "bad handle" in params["actors"]:
            raise ba.requests.HTTPError("400")
        return fake_get(url, params)

    monkeypatch.setattr(ba.requests, "get", get)
    accounts = ba.add_profiles(ba.get_accounts_from_handles("alice.test,bad handle"))
    assert accounts[0]["description"] == "Studies lichens"


TEXT = "Lichen symbiosis research in boreal forests. " * 5


def test_keywords_use_current_interpreter_without_the_venv(monkeypatch):
    real = ba.os.path.exists
    monkeypatch.setattr(ba.os.path, "exists", lambda p: p != ba.VENV_PYTHON and real(p))
    ran = []

    def fake_run(cmd, **kw):
        ran.append(cmd[0])
        return ba.subprocess.CompletedProcess(cmd, 1, "", "ModuleNotFoundError: No module named 'yake'")

    monkeypatch.setattr(ba.subprocess, "run", fake_run)
    assert ba.extract_keywords(TEXT) == []
    assert ran == [sys.executable]


def test_missing_yake_is_reported(monkeypatch, capsys):
    monkeypatch.setattr(ba.subprocess, "run", lambda cmd, **kw: ba.subprocess.CompletedProcess(
        cmd, 1, "", "ModuleNotFoundError: No module named 'yake'"))
    assert ba.extract_keywords(TEXT) == []
    assert "yake is not installed" in capsys.readouterr().err


def test_reposts_do_not_count_toward_keywords():
    feed = [{"post": {"record": {"text": "mine"}}},
            {"post": {"record": {"text": "theirs"}}, "reason": {"$type": "app.bsky.feed.defs#reasonRepost"}}]
    assert ba.extract_text_from_posts(feed) == "mine"
