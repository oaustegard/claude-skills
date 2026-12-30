import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "scripts" / "build.py"


def test_out_creates_missing_directory(tmp_path):
    out = tmp_path / "new" / "dir" / "out.html"
    subprocess.run([sys.executable, str(BUILD), "build", "freeform", "--set", "title=T",
                    "--set", "body_html=<p>x</p>", "--out", str(out)], check=True)
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")
