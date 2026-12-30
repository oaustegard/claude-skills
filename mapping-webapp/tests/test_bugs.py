"""Gated detection, --viewport honesty and missing-key handling. webctl and the API are mocked."""
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SKILL), str(SKILL / "scripts")]

from scripts import analyze, capture, discover, featuremap, verify  # noqa: E402
from scripts.auth_instructions import generate_auth_instructions  # noqa: E402
from scripts.discover import PageInfo  # noqa: E402
from scripts.environment import Environment  # noqa: E402


def fake_webctl(monkeypatch, url, snapshot):
    def run(*args, **kwargs):
        if args[0] == "status":
            return f"Session: default\nURL: \x1b[4;36m{url}\x1b[0m\nTitle: T"
        if args[0] == "snapshot":
            return snapshot
        if args[0] == "screenshot":
            Path(args[-1]).write_bytes(b"png")
        return ""
    monkeypatch.setattr(capture, "run_webctl", run)


@pytest.mark.parametrize("landed, snapshot, reason", [
    ("https://x.test/login", '@e1 heading "Welcome"', "redirected"),
    ("https://x.test/dash", '@e1 textbox "Password"', "password"),
])
def test_gated_page_is_marked(tmp_path, monkeypatch, landed, snapshot, reason):
    fake_webctl(monkeypatch, landed, snapshot)
    page = PageInfo(url="https://x.test/dash", path="/dash")
    monkeypatch.setattr(verify, "describe_page", lambda *a: pytest.fail("vision called"))
    cap, desc = verify.verify_page(
        page, {"path": "/dash", "description": "D"}, tmp_path, tmp_path)
    assert page.gated and reason in page.gate_reason
    assert desc["error"].startswith("GATED")
    text = generate_auth_instructions([cap, cap], tmp_path)
    assert text.count("**Page ") == 1


@pytest.mark.parametrize("path, landed", [
    ("/", "https://x.test/"),
    ("/about.html", "https://x.test/about"),
])
def test_public_page_with_login_link_is_not_gated(tmp_path, monkeypatch, path, landed):
    fake_webctl(monkeypatch, landed, '@e1 link "Sign in"')
    page = PageInfo(url="https://x.test" + path, path=path)
    cap = capture.capture_page(page, tmp_path)
    assert not page.gated and not cap.capture_error


def setup_main(monkeypatch, tmp_path, *extra):
    (tmp_path / "index.html").write_text("<title>Home</title>")
    monkeypatch.setattr(sys, "argv", [
        "featuremap.py", "--app-url", "https://x.test", "--codebase", str(tmp_path), *extra])
    monkeypatch.setattr(featuremap, "load_cache", lambda c: object())
    monkeypatch.setattr(discover, "discover_html_files", lambda c: [])
    monkeypatch.setattr(featuremap, "is_webctl_available", lambda: False)
    monkeypatch.setattr(featuremap, "detect_environment", lambda: Environment("local", 0, False))


def test_viewport_is_reported_as_ignored(tmp_path, monkeypatch, capsys):
    setup_main(monkeypatch, tmp_path, "--viewport", "800x600")
    monkeypatch.setattr(featuremap, "analyze_pages", lambda pages, *a, **k: [])
    featuremap.main()
    assert "--viewport is ignored" in capsys.readouterr().err


def test_missing_api_key_is_one_line(tmp_path, monkeypatch, capsys):
    setup_main(monkeypatch, tmp_path, "--code-only")
    monkeypatch.setattr(analyze, "find_skill", lambda name: None)
    monkeypatch.setattr(analyze, "find_relevant_code_context", lambda *a: "")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert featuremap.main() == 1
    err = capsys.readouterr().err.strip()
    assert "No Anthropic API key" in err and "\n" not in err
