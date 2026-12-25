import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "skills.py"


def search(tmp_path, frontmatter, query):
    skill = tmp_path / "demo"
    skill.mkdir()
    (skill / "SKILL.md").write_text(f"---\n{frontmatter}\n---\nbody\n", encoding="utf-8")
    env = {**os.environ, "SKILLS_DIR": str(tmp_path), "PYTHONIOENCODING": "utf-8"}
    run = subprocess.run([sys.executable, str(SCRIPT), "search", query],
                         env=env, capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    return run.stdout


def test_description_as_last_frontmatter_key(tmp_path):
    out = search(tmp_path, "name: demo\ndescription: frobnicates widgets", "frobnicates")
    assert out == "demo\tfrobnicates widgets\n"


def test_block_scalar_indicator_is_not_part_of_description(tmp_path):
    out = search(tmp_path, "name: demo\ndescription: >-\n  frobnicates\n  widgets\nx: 1", "frobnicates")
    assert out == "demo\tfrobnicates widgets\n"


def test_quoted_description_is_unquoted(tmp_path):
    out = search(tmp_path, 'name: demo\ndescription: "frobnicates widgets"', "frobnicates")
    assert out == "demo\tfrobnicates widgets\n"
