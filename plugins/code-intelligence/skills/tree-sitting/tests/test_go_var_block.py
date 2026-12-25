import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "treesit.py"


def test_grouped_go_var_block_yields_symbols(tmp_path):
    (tmp_path / "g.go").write_text("package a\n\nvar (\n\tx = 1\n\ty = 2\n)\n\nvar z = 3\n")
    out = subprocess.run([sys.executable, str(CLI), str(tmp_path), "--no-cache", "symbols:g.go"],
                         capture_output=True, text=True, check=True).stdout
    for row in ("x (variable) :4-4", "y (variable) :5-5", "z (variable) :8-8"):
        assert row in out
