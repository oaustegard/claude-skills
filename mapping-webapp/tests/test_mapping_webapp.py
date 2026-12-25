"""Pipeline tests. The Claude API and the tree-sitting scan are mocked."""
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SKILL), str(SKILL / "scripts")]

from scripts import analyze, discover, featuremap  # noqa: E402
from scripts.assemble import assemble_features_md  # noqa: E402
from scripts.capture import PageCapture  # noqa: E402
from scripts.environment import Environment  # noqa: E402


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(monkeypatch, codebase, *extra):
    monkeypatch.setattr(sys, "argv", [
        "featuremap.py", "--app-url", "https://x.test/app", "--codebase", str(codebase),
        "--code-only", *extra])
    monkeypatch.setattr(featuremap, "load_cache", lambda c: object())
    monkeypatch.setattr(discover, "discover_html_files", lambda c: [])
    monkeypatch.setattr(featuremap, "detect_environment", lambda: Environment("local", 0, False))
    monkeypatch.setattr(featuremap, "analyze_pages", lambda pages, *a, **k: [
        {"path": p.path, "url": p.url, "description": "DESC", "error": "", "source": "code"}
        for p in pages])
    assert featuremap.main() == 0
    return (codebase / "_FEATURES.md").read_text(encoding="utf-8")


def test_scan_results_respect_skip_lists(tmp_path, monkeypatch):
    monkeypatch.setattr(discover, "discover_html_files",
                        lambda c: ["sub/404.html", "dist/x.html", "ok.html"])
    paths = [p.path for p in discover.discover_from_code(tmp_path, "https://x.test")]
    assert paths == ["/ok.html"]


def test_script_refs_resolve_inside_the_codebase(tmp_path):
    root = tmp_path / "my app"
    write(root / "sub" / "page.html",
          '<script src="/root.js?v=2"></script><script src="../../outside.js"></script>')
    write(root / "root.js", "function rootFn(){}")
    write(tmp_path / "outside.js", "SECRET")
    context = analyze._read_source_context(root.resolve(), "/sub/page.html")
    assert "rootFn" in context
    assert "SECRET" not in context


def test_root_route_keeps_app_url_subpath():
    pages = featuremap._parse_routes("/,/r", "https://x.test/app")
    assert [p.url for p in pages] == ["https://x.test/app/", "https://x.test/app/r"]


def test_verify_only_keeps_prior_descriptions(tmp_path, monkeypatch):
    write(tmp_path / "index.html", "<title>Home</title>")
    run(monkeypatch, tmp_path)
    out = run(monkeypatch, tmp_path, "--verify-only")
    assert "DESC" in out and "NO_PRIOR" not in out


def test_page_titles_appear_in_headings(tmp_path, monkeypatch):
    write(tmp_path / "index.html", "<title>Accueil é</title>")
    assert "### Accueil é (`/`)" in run(monkeypatch, tmp_path)


def test_relative_screenshots_dir_links_from_output_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    page = discover.PageInfo(url="u", path="/")
    md = assemble_features_md(
        [{"path": "/", "description": "d", "source": "verified"}],
        [PageCapture(page=page, screenshot_path="shots/index.png")],
        output_path=tmp_path / "docs" / "F.md")
    assert "](../shots/index.png)" in md
