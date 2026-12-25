"""Runs the shell snippets SKILL.md documents, in a throwaway repository."""
import os, re, subprocess
from pathlib import Path

SKILL = (Path(__file__).resolve().parent.parent / "SKILL.md").read_text(encoding="utf-8")
BLOCKS = re.findall(r"```bash\n(.*?)```", SKILL, re.S)


def _block(marker):
    return next(b for b in BLOCKS if marker in b)


def _sh(tmp, script):
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["bash", "-c", script], cwd=tmp, env=env, check=True,
                          capture_output=True, encoding="utf-8").stdout


def test_baseline_snippet_creates_the_ref_format_patch_uses(tmp_path):
    (tmp_path / "a.txt").write_text("one\n")
    _sh(tmp_path, _block('git commit -m "Baseline'))
    (tmp_path / "a.txt").write_text("two\n")
    _sh(tmp_path, "git commit -qam edit")
    assert "+two" in _sh(tmp_path, "git format-patch --stdout baseline..HEAD")


def test_binary_check_is_silent_when_only_text_changed(tmp_path):
    snippet = _block("xargs")
    (tmp_path / "my café.txt").write_text("one\n")
    _sh(tmp_path, "git init -q && git add -A && git commit -qm b")
    assert _sh(tmp_path, snippet + "true") == ""          # nothing modified
    (tmp_path / "my café.txt").write_text("two\n")
    assert _sh(tmp_path, snippet + "true") == ""          # spaces, non-ASCII


def test_pr_description_lists_non_ascii_names_readably(tmp_path):
    (tmp_path / "café.txt").write_text("one\n")
    _sh(tmp_path, "git init -q && git add -A && git commit -qm b")
    (tmp_path / "café.txt").write_text("two\n")
    assert "- `café.txt`" in _sh(tmp_path, _block("## Summary"))


def test_binary_check_reports_binaries_but_not_json_or_csv(tmp_path):
    files = {"d.json": b'{"a": 1}\n', "d.csv": b"a,b\n1,2\n3,4\n", "d.bin": b"\0\1\2\n"}
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    _sh(tmp_path, "git init -q && git add -A && git commit -qm b")
    for name, data in files.items():
        (tmp_path / name).write_bytes(data + data.split(b"\n")[-2] + b"\n")
    out = _sh(tmp_path, _block("xargs") + "true")
    assert "d.bin" in out and "d.json" not in out and "d.csv" not in out, out
