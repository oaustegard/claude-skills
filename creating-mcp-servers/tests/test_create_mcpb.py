"""create_mcpb.py, run as a command on real files."""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "create_mcpb.py"


def run(cwd, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd,
                          capture_output=True, text=True, timeout=60)


def names(p):
    with zipfile.ZipFile(p) as z:
        return z.namelist()


def server(d, src='from fastmcp import FastMCP\nmcp = FastMCP(name="s")\n'):
    d.mkdir(exist_ok=True)
    (d / "server.py").write_text(src)
    return d


def test_manifest_is_named_as_documented(tmp_path):
    server(tmp_path)
    assert run(tmp_path, "server.py").returncode == 0
    assert "manifest.json" in names(tmp_path / "s.mcpb")


def test_include_under_a_directory_whose_name_contains_venv_or_git(tmp_path):
    d = server(tmp_path / "my.github venvs")
    (d / "assets").mkdir()
    (d / "assets" / "a.txt").write_text("é")
    (d / ".gitignore").write_text("x")
    (d / "assets" / ".git").mkdir()
    (d / "assets" / ".git" / "HEAD").write_text("x")
    p = run(d, "server.py", "--include", "assets/", "--include", ".gitignore")
    assert p.returncode == 0, p.stderr
    got = names(d / "s.mcpb")
    assert "assets/a.txt" in got and ".gitignore" in got
    assert "assets/.git/HEAD" not in got


def test_include_that_matches_nothing_fails(tmp_path):
    server(tmp_path)
    p = run(tmp_path, "server.py", "--include", "missing.txt")
    assert p.returncode != 0
    assert "missing.txt" in p.stdout + p.stderr
    assert not (tmp_path / "s.mcpb").exists()


def test_include_license_is_not_stored_twice(tmp_path):
    server(tmp_path)
    (tmp_path / "LICENSE").write_text("MIT")
    assert run(tmp_path, "server.py", "--include", "LICENSE").returncode == 0
    assert names(tmp_path / "s.mcpb").count("LICENSE") == 1


def test_requirement_comments_are_not_passed_to_uv(tmp_path):
    server(tmp_path)
    (tmp_path / "requirements.txt").write_text("requests>=2  # http\n")
    assert run(tmp_path, "server.py").returncode == 0
    with zipfile.ZipFile(tmp_path / "s.mcpb") as z:
        m = json.loads(z.read([n for n in z.namelist() if n.endswith(".json")][0]))
    assert "requests>=2" in m["server"]["mcp_config"]["args"]
