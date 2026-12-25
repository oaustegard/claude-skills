"""The starter spec printed by `describe design.design_system` must build."""
import json
import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "scripts" / "build.py"


def _run(*args):
    return subprocess.run([sys.executable, "-B", str(BUILD), *args],
                          capture_output=True, text=True)


def test_design_system_starter_spec_builds(tmp_path):
    out = _run("describe", "design.design_system").stdout
    skeleton = out.split("```json\n")[1].split("\n```")[0]
    assert isinstance(json.loads(skeleton)["colors"], dict)
    spec = tmp_path / "spec.json"
    spec.write_text(skeleton)
    built = _run("build", "design.design_system", "--spec", str(spec))
    assert built.returncode == 0, built.stderr


def test_slide_deck_starter_spec_builds(tmp_path):
    out = _run("describe", "deck.slide_deck").stdout
    spec = tmp_path / "spec.json"
    spec.write_text(out.split("```json\n")[1].split("\n```")[0])
    built = _run("build", "deck.slide_deck", "--spec", str(spec), "--out", str(tmp_path / "o.html"))
    assert built.returncode == 0, built.stderr
