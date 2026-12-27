"""design_check.cjs renders HTM pages and reports faults, and never calls an unrendered page clean.

Needs Node, Playwright for Node, and registry.npmjs.org on the first run; skipped without them.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CHECK = SCRIPTS / "design_check.cjs"

HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Tides</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<script type="importmap">{"imports":{"preact":"./vendor/preact.module.js","preact/hooks":"./vendor/hooks.module.js",
"htm":"./vendor/htm.module.js","htm/preact":"./vendor/htm-preact.module.js"}}</script></head>
<body style="font:16px/1.5 Georgia,serif;margin:2rem;color:#222;background:#fff"><div id="app"></div>
<script type="module">
import { render } from 'preact'; import { useState } from 'preact/hooks'; import { html } from 'htm/preact';
"""
APP = """const App = () => { const [open, set] = useState(false); return html`<main style="max-width:32rem">
<h1>Tide table</h1><p>Two tides a day at the pier.</p>
<button style="font-size:16px;padding:8px 16px" onClick=${() => set(true)}>Details</button>
${open && html`<p style="color:#ccc">The second tide is the higher of the two this week.</p>`}</main>`; };
"""
DRAW = "render(html`<${App}/>`, document.getElementById('app'));"
TAIL = "\n</script></body></html>"
OPEN = "document.querySelector('button').click()"


@pytest.fixture(scope="session")
def vendor(tmp_path_factory):
    if not shutil.which("node") or subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode:
        pytest.skip("needs Node with Playwright")
    out = tmp_path_factory.mktemp("v") / "vendor"
    if subprocess.run(["bash", str(SCRIPTS / "vendor.sh"), str(out)], capture_output=True).returncode:
        pytest.skip("needs registry.npmjs.org")
    return out


def check(tmp_path, vendor, page, *args):
    shutil.copytree(vendor, tmp_path / "vendor")
    (tmp_path / "index.html").write_text(page)
    r = subprocess.run(["node", str(CHECK), str(tmp_path), "--json", "--size", "1280x800", *args],
                       capture_output=True, text=True, timeout=110)
    assert r.stdout, r.stderr
    out = json.loads(r.stdout)
    assert out["status"] == r.returncode
    return r.returncode, {x["rule"]: x["fix"] for x in out["rules"]}, out["views"][0]["blocked"]


def test_a_sound_page_is_clean(tmp_path, vendor):
    assert check(tmp_path, vendor, HEAD + APP + DRAW + TAIL) == (0, {}, None)


def test_a_state_behind_a_click_is_checked(tmp_path, vendor):
    status, rules, _ = check(tmp_path, vendor, HEAD + APP + DRAW + TAIL, "--do", OPEN)
    assert status == 1 and rules["low-contrast"] is True


def test_a_page_that_draws_late_is_waited_for(tmp_path, vendor):
    late = "setTimeout(() => {" + DRAW + "}, 2500);"
    status, rules, _ = check(tmp_path, vendor, HEAD + APP.replace("useState(false)", "useState(true)") + late + TAIL)
    assert status == 1 and rules["low-contrast"] is True


def test_a_blank_page_is_not_clean(tmp_path, vendor):
    status, _, blocked = check(tmp_path, vendor, HEAD + APP + TAIL)
    assert status == 2 and blocked == "the page is blank"


def test_a_missing_module_is_not_clean(tmp_path, vendor):
    page = (HEAD + APP + DRAW + TAIL).replace("vendor/hooks.module.js", "vendor/gone.js")
    page = page.replace('<div id="app">', '<p>Loading</p><div id="app">')
    status, _, blocked = check(tmp_path, vendor, page)
    assert status == 2 and "vendor/gone.js" in blocked


def test_taste_rules_do_not_fail_the_page(tmp_path, vendor):
    gradient = "font-size:48px;background:linear-gradient(90deg,#7c3aed,#06b6d4);-webkit-background-clip:text;color:transparent"
    page = (HEAD + APP + DRAW + TAIL).replace("<h1>", f'<h1 style="{gradient}">')
    status, rules, _ = check(tmp_path, vendor, page)
    assert status == 0 and rules["gradient-text"] is False


def test_a_missing_page_is_an_error(tmp_path):
    if not shutil.which("node"):
        pytest.skip("needs Node")
    r = subprocess.run(["node", str(CHECK), str(tmp_path / "nope")], capture_output=True, text=True)
    assert r.returncode == 2 and "no such page" in r.stderr


def test_no_option_turns_the_isolation_off():
    text = CHECK.read_text()
    assert "--no-jail" not in text
    assert set(re.findall(r"process\.env\.(\w+)", text)) == {"PATH", "PLAYWRIGHT_BROWSERS_PATH"}
