import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(script, root):
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(root)],
                          capture_output=True, text=True)


def repo(tmp_path, links):
    (tmp_path / "area").mkdir()
    (tmp_path / "area" / "my feature.md").write_text(
        "# F\n\n## Open questions and verification\n\nVerified against repo commit `abcdef1`\n")
    (tmp_path / "README.md").write_text(
        "# R\n\n## Coverage\n\n| Doc | Status |\n|---|---|\n| area/my feature.md | drafted |\n\n" + links)


def test_links_to_names_with_spaces(tmp_path):
    repo(tmp_path, "[a](area/my%20feature.md)\n[b](<area/my feature.md>)\n[c](<area/gone file.md>)\n")
    r = run("check_links.py", tmp_path)
    assert "3 relative links, 1 broken" in r.stdout, r.stdout
    assert "missing file: area/gone file.md" in r.stdout


def test_coverage_row_with_space(tmp_path):
    repo(tmp_path, "")
    r = run("check_structure.py", tmp_path)
    assert r.returncode == 0, r.stdout


def test_missing_root_is_not_success(tmp_path):
    assert run("check_links.py", tmp_path / "nope").returncode != 0
