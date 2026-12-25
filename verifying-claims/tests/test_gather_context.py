import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "gather_context.py"
sys.path.insert(0, str(SCRIPT.parent))

import gather_context as gc  # noqa: E402


def _run(*args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8",
    )


def test_document_with_code_fences_stays_inside_one_block():
    doc = "# T\n\n```bash\nls\n```\n\n````md\nx\n````\n\nend"

    out = gc.render_md("d.md", doc, [], [])

    block = re.search(r"^(`{3,})markdown\n(.*?)^\1$", out, re.M | re.S)
    assert block.group(2) == doc + "\n"


def test_missing_src_or_tests_path_is_an_error(tmp_path):
    doc = tmp_path / "d.md"
    doc.write_text("x", encoding="utf-8")
    for flag in ("--src", "--tests"):
        run = _run("--doc", str(doc), flag, str(tmp_path / "no such.py"))
        assert run.returncode == 2
        assert "no such.py" in run.stderr


def test_positional_only_defaults_are_kept(tmp_path):
    src = tmp_path / "m.py"
    src.write_text("def f(a, b=1, /): pass\ndef g(a=1, /, b=2): pass\n", encoding="utf-8")

    sigs = [d["sig"] for d in gc.api_surface([str(src)])[0]["defs"]]

    assert sigs == ["a, b=..., /", "a=..., /, b=..."]


def test_utf8_bom_files_are_parsed(tmp_path):
    src = tmp_path / "test_m.py"
    src.write_text("def test_a():\n    assert True\n", encoding="utf-8-sig")

    assert gc.api_surface([str(src)])[0]["defs"][0]["name"] == "test_a"
    assert gc.test_inventory([str(src)])[0]["tests"][0]["name"] == "test_a"


def test_unparsable_test_file_is_reported_not_dropped(tmp_path):
    bad = tmp_path / "test_bad.py"
    bad.write_text("def test_a(:\n", encoding="utf-8")

    out = gc.render_md("d.md", "x", [], gc.test_inventory([str(bad)]))

    assert "test_bad.py" in out
    assert "parse error" in out


def test_defs_under_top_level_if_and_try_are_in_the_surface(tmp_path):
    src = tmp_path / "m.py"
    src.write_text(
        "import sys\n"
        "if sys:\n    def a(): pass\nelse:\n    def a(x): pass\n"
        "try:\n    def b(): pass\nexcept ImportError:\n    def c(): pass\n"
        "else:\n    class D: pass\nfinally:\n    def e(): pass\n"
        "if __name__ == '__main__':\n    def script_only(): pass\n",
        encoding="utf-8")

    names = [d["name"] for d in gc.api_surface([str(src)])[0]["defs"]]

    assert names == ["a", "a", "b", "c", "D", "e"]
