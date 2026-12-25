"""gather.py / check.py end to end. Needs tree-sitter and the sibling tree-sitting skill."""
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(script, *args, cwd):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          cwd=cwd, capture_output=True, text=True)


def test_files_merely_containing_test_or_spec_are_not_tests(tmp_path):
    repo = tmp_path / "repo"
    (repo / "latest").mkdir(parents=True)
    (repo / "latest" / "contest.py").write_text("def newest():\n    pass\n")
    (repo / "inspector.py").write_text("def peek():\n    pass\n")
    (repo / "test_a.py").write_text("def helper_a():\n    pass\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "b.py").write_text("def helper_b():\n    pass\n")
    out = run("gather.py", repo, cwd=tmp_path).stdout
    api = out.split("## Public API")[1].split("## Key Source")[0]
    assert "newest" in api and "peek" in api
    assert "helper_a" not in api and "helper_b" not in api
    assert "Public symbols: 2 | Source files: 2" in out


def test_relative_features_path_is_found_in_the_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "sub").mkdir(parents=True)
    (repo / "a.py").write_text("def go():\n    pass\n")
    (repo / "_FEATURES.md").write_text("## Go\n`a.py#go`\n[s](sub/_FEATURES.md)\n")
    (repo / "sub" / "_FEATURES.md").write_text("# Features: sub\n")
    for where in (tmp_path, repo):
        done = run("check.py", repo, "--features", "_FEATURES.md", cwd=where)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "Feature files: 2" in done.stdout


def test_skip_adds_to_the_default_skip_list(tmp_path):
    repo = tmp_path / "repo"
    for d in ("node_modules", "extra"):
        (repo / d).mkdir(parents=True)
        (repo / d / "x.py").write_text(f"def in_{d}():\n    pass\n")
    (repo / "a.py").write_text("def go():\n    pass\n")
    (repo / "_FEATURES.md").write_text("## Go\n`a.py#go`\n")
    out = run("gather.py", repo, "--skip", "extra", cwd=tmp_path).stdout
    assert "go" in out and "in_node_modules" not in out and "in_extra" not in out
    done = run("check.py", repo, "--skip", "extra", "-v", cwd=tmp_path)
    assert "Feature files: 1" in done.stdout
    assert "in_node_modules" not in done.stdout and "in_extra" not in done.stdout
