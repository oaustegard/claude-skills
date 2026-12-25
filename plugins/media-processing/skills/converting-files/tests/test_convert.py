import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "convert.py"
need = pytest.mark.skipif(
    not (shutil.which("pandoc") and shutil.which("libreoffice")),
    reason="needs pandoc and libreoffice",
)


def run(cwd, *args):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], cwd=cwd,
                          capture_output=True, text=True, timeout=200)


def docx(tmp_path):
    (tmp_path / "a.md").write_text("hello\n")
    subprocess.run(["pandoc", "a.md", "-o", "r é.docx"], cwd=tmp_path, check=True)


@need
def test_libreoffice_keeps_same_stem_sibling(tmp_path):
    docx(tmp_path)
    (tmp_path / "r é.pdf").write_text("KEEP")
    assert run(tmp_path, "r é.docx", "new.pdf").returncode == 0
    assert (tmp_path / "r é.pdf").read_text() == "KEEP"
    assert (tmp_path / "new.pdf").read_bytes().startswith(b"%PDF")


@need
def test_libreoffice_with_extra_flag(tmp_path):
    docx(tmp_path)
    r = run(tmp_path, "r é.docx", "x.pdf", "--norestore")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "x.pdf").read_bytes().startswith(b"%PDF")


@need
@pytest.mark.parametrize("target", ["xlsx", "ods", "xls"])
def test_csv_to_spreadsheet_is_a_spreadsheet(tmp_path, target):
    (tmp_path / "d.csv").write_text("a,b\n1,2\n")
    out = tmp_path / f"o.{target}"
    assert run(tmp_path, "d.csv", out.name).returncode == 0
    head = out.read_bytes()
    if target == "xls":
        assert head.startswith(b"\xd0\xcf\x11\xe0")
    else:
        assert zipfile.is_zipfile(out)


@pytest.mark.parametrize("target", ["doc", "ppt", "xlsx", "ods"])
def test_markdown_never_routed_to_pandoc_for_unwritable_office(tmp_path, target):
    r = run(tmp_path, "--plan", "a.md", f"a.{target}")
    assert "engine: pandoc" not in r.stdout


def test_markdown_to_jira_has_a_route(tmp_path):
    r = run(tmp_path, "--plan", "a.md", "a.jira")
    assert r.returncode == 0 and "engine: pandoc" in r.stdout


@pytest.mark.parametrize("args", [["a", "b", "--engine"],
                                  ["--plan", "a.md", "a.html", "--engine", "nope"]])
def test_bad_engine_arg_exits_4(tmp_path, args):
    assert run(tmp_path, *args).returncode == 4


@pytest.mark.skipif(not shutil.which("convert"), reason="needs ImageMagick")
def test_multi_frame_gif_to_png_lists_the_frames(tmp_path):
    subprocess.run(["convert", "-size", "8x8", "xc:red", "xc:blue", "a.gif"], cwd=tmp_path, check=True)
    r = run(tmp_path, "a.gif", "f.png")
    assert r.returncode == 0, r.stderr
    assert "f-0.png" in r.stdout and "f-1.png" in r.stdout
    assert (tmp_path / "f-1.png").exists()


@pytest.mark.parametrize("source", ["xlsx", "xls", "ods", "doc", "ppt"])
def test_no_libreoffice_markdown_export_is_reported(tmp_path, source):
    r = run(tmp_path, "--plan", f"a.{source}", "a.md")
    assert r.returncode == 2
    assert "NO ROUTE" in r.stderr
