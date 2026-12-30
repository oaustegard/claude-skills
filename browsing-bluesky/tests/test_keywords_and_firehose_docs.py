import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bsky

TEXT = "Lichen symbiosis research in boreal forests. " * 5


def _no_yake(ran):
    def run(cmd, **kw):
        ran.append(cmd[0])
        return subprocess.CompletedProcess(cmd, 1, "", "ModuleNotFoundError: No module named 'yake'")
    return run


def test_keywords_use_current_interpreter_and_say_yake_is_missing(monkeypatch, capsys):
    real = bsky.os.path.exists
    monkeypatch.setattr(bsky.os.path, "exists", lambda p: p != bsky.VENV_PYTHON and real(p))
    ran = []
    monkeypatch.setattr(bsky.subprocess, "run", _no_yake(ran))
    assert bsky.extract_keywords(TEXT) == []
    assert ran == [sys.executable]
    assert "yake is not installed" in capsys.readouterr().err


def test_reposts_do_not_count_toward_an_accounts_keywords(monkeypatch):
    monkeypatch.setattr(bsky, "get_profile", lambda h: {"handle": "me.test"})
    monkeypatch.setattr(bsky, "get_user_posts", lambda h, limit: [
        {"author_handle": "me.test", "text": "mine"}, {"author_handle": "other.test", "text": "theirs"}])
    seen = []
    monkeypatch.setattr(bsky, "extract_keywords", lambda text, stopwords: seen.append(text) or [])
    assert bsky.analyze_account("ME.test")["post_count"] == 1
    assert seen == ["mine"]


def test_skill_md_describes_the_entities_the_sampler_extracts():
    line = next(l for l in (ROOT / "SKILL.md").read_text().splitlines() if l.startswith("- **entities**"))
    assert "capitalized phrases" in line and "hashtags" not in line
