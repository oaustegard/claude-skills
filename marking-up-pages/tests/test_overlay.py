"""Regression tests for overlay.js in headless Chromium."""
import os
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
OVERLAY = (Path(__file__).resolve().parents[1] / "scripts" / "overlay.js").read_text()
PAGE = ('<meta charset="utf-8"><body style="margin:0">'
        '<input type="password" value="hunter2secret" style="position:absolute;left:100px;top:100px;width:200px;height:30px">')


@pytest.fixture
def page():
    with sync_api.sync_playwright() as p:
        exe = "/opt/pw-browsers/chromium"  # preinstalled browser, when present
        browser = p.chromium.launch(executable_path=exe if os.path.isfile(exe) else None)
        pg = browser.new_page(viewport={"width": 800, "height": 600})
        pg.route("http://scrawl.test/**", lambda r: r.fulfill(body=PAGE, content_type="text/html"))
        pg.goto("http://scrawl.test/")
        pg.evaluate(OVERLAY)
        yield pg
        browser.close()


def dot(pg, x=150, y=115):
    pg.mouse.click(x, y)


def test_password_value_is_not_exported(page):
    dot(page)
    out = page.evaluate("JSON.stringify(__scrawl.export()) + __scrawl.summary()")
    assert 'input' in out
    assert "hunter2secret" not in out


def test_enter_during_ime_composition_keeps_note_open(page):
    dot(page)
    page.evaluate("""document.querySelector('#__scrawl-host').shadowRoot.querySelector('textarea')
        .dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', isComposing: true, bubbles: true}))""")
    assert page.evaluate("__scrawl.status().editingNote") is True
    page.keyboard.press("Enter")
    assert page.evaluate("__scrawl.status().editingNote") is False


def test_destroy_forget_stays_forgotten(page):
    dot(page)
    page.keyboard.press("Enter")
    page.evaluate("__scrawl.destroy(true)")
    page.keyboard.press("Control+z")
    assert page.evaluate("sessionStorage.length") == 0
