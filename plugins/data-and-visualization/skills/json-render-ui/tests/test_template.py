"""Render assets/template.html in headless Chromium (CDN modules fetched by Python)."""
import json
import os
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

TEMPLATE = (Path(__file__).resolve().parents[1] / "assets" / "template.html").read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Chrome/130"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(), r.headers.get("content-type", "text/javascript")


@pytest.fixture(scope="module")
def browser():
    try:
        _fetch("https://esm.sh/*preact@10.23.1")
    except OSError as e:
        pytest.skip(f"CDN unreachable: {e}")
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        yield b
        b.close()


def render(browser, tree):
    html = re.sub(r"const UI_TREE = \{.*?\n    \};", lambda m: "const UI_TREE = " + json.dumps(tree) + ";",
                  TEMPLATE, count=1, flags=re.S)
    page = browser.new_page(timezone_id="America/New_York", locale="en-US")

    def route(r):
        if r.request.url == "https://app.test/":
            return r.fulfill(body=html, content_type="text/html; charset=utf-8")
        body, ctype = _fetch(r.request.url)
        r.fulfill(body=body, content_type=ctype, headers={"access-control-allow-origin": "*"})

    page.route("**/*", route)
    page.goto("https://app.test/")
    page.wait_for_selector("#app > *", timeout=30000)
    return page


def one(type_, props, data=None, **extra):
    return {"root": "a", "elements": {"a": {"key": "a", "type": type_, "props": props, **extra}},
            "data": data or {}}


@pytest.mark.parametrize("cond", [
    {"neq": [{"path": "/n"}, 3]},
    {"gt": [{"path": "/n"}, 5]},
    {"gte": [{"path": "/n"}, 4]},
    {"lt": [{"path": "/n"}, 2]},
    {"lte": [{"path": "/n"}, 2]},
])
def test_false_comparison_hides(browser, cond):
    tree = {"root": "s", "data": {"n": 3}, "elements": {
        "s": {"key": "s", "type": "Stack", "props": {}, "children": ["x", "y"]},
        "x": {"key": "x", "type": "Text", "props": {"content": "HIDDEN"}, "visible": cond},
        "y": {"key": "y", "type": "Text", "props": {"content": "SHOWN"}},
    }}
    assert render(browser, tree).inner_text("#app").strip() == "SHOWN"


def test_eq_against_null_renders(browser):
    tree = one("Text", {"content": "SHOWN"}, {"v": None}, visible={"eq": [{"path": "/v"}, None]})
    assert render(browser, tree).inner_text("#app").strip() == "SHOWN"


def test_one_point_line_chart_has_numbers(browser):
    tree = one("Chart", {"type": "line", "dataPath": "/d"}, {"d": [{"label": "Jan", "value": 5}]})
    assert "NaN" not in render(browser, tree).inner_html("#app")


def test_single_slice_pie_is_visible(browser):
    tree = one("Chart", {"type": "pie", "dataPath": "/d"}, {"d": [{"label": "All", "value": 5}]})
    box = render(browser, tree).eval_on_selector("#app svg path", "p => p.getBBox().width")
    assert box > 40


def test_date_only_value_keeps_its_day(browser):
    tree = one("Table", {"dataPath": "/r", "columns": [{"key": "d", "label": "D", "format": "date"}]},
               {"r": [{"d": "2026-01-15"}]})
    assert "1/15/2026" in render(browser, tree).inner_text("#app")


def test_json_pointer_escapes_are_decoded(browser):
    data = {"a/b": "SLASH", "m~n": "TILDE", "~1": "LITERAL"}
    tree = {"root": "s", "data": data, "elements": {
        "s": {"key": "s", "type": "Stack", "props": {}, "children": ["x", "y", "z"]},
        **{k: {"key": k, "type": "Metric", "props": {"label": k, "valuePath": p, "format": "text"}}
           for k, p in (("x", "/a~1b"), ("y", "/m~0n"), ("z", "/~01"))},
    }}
    text = render(browser, tree).inner_text("#app")
    assert all(v in text for v in data.values()), text


def test_select_writes_through_escaped_pointer(browser):
    tree = {"root": "s", "data": {"a/b": "1"}, "elements": {
        "s": {"key": "s", "type": "Stack", "props": {}, "children": ["sel", "m"]},
        "sel": {"key": "sel", "type": "Select", "props": {"bindPath": "/a~1b", "options": [
            {"value": "1", "label": "one"}, {"value": "2", "label": "TWO"}]}},
        "m": {"key": "m", "type": "Metric", "props": {"label": "v", "valuePath": "/a~1b", "format": "text"}},
    }}
    page = render(browser, tree)
    assert page.input_value("select") == "1"
    page.select_option("select", "2")
    page.wait_for_function("document.querySelector('#app').innerText.includes('\\n2')", timeout=5000)


def chart(browser, type_, values):
    data = {"d": [{"label": f"L{i}", "value": v} for i, v in enumerate(values)]}
    tree = one("Chart", {"type": type_, "dataPath": "/d"}, data)
    return render(browser, tree)


@pytest.mark.parametrize("values", [[5, -5], [-3, -6]])
def test_negative_bars_are_drawn_inside_the_plot(browser, values):
    boxes = chart(browser, "bar", values).eval_on_selector_all(
        "#app svg rect", "rs => rs.map(r => [r.getBBox().y, r.getBBox().height])")
    assert all(h > 0 and y >= 0 and y + h <= 60.001 for y, h in boxes), boxes


@pytest.mark.parametrize("type_", ["line", "area"])
def test_negative_points_stay_inside_the_plot(browser, type_):
    ys = chart(browser, type_, [5, -5, 2]).eval_on_selector_all(
        "#app svg circle", "cs => cs.map(c => +c.getAttribute('cy'))")
    assert all(0 <= y <= 60 for y in ys), ys


def test_all_zero_pie_says_no_data(browser):
    page = chart(browser, "pie", [0, 0])
    assert "NaN" not in page.inner_html("#app")
    assert "No data" in page.inner_text("#app")


def test_pie_ignores_negative_values(browser):
    paths = chart(browser, "pie", [5, -3]).eval_on_selector_all(
        "#app svg path", "ps => ps.map(p => p.getBBox().width * p.getBBox().height)")
    # The one positive value is the whole pie; the negative one has no area.
    assert paths[0] > 1600 and paths[1] < 1, paths
