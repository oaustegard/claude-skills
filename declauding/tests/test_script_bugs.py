"""declaude_diff, declaude_review and fresh_eyes on inputs they used to get wrong."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import declaude_diff as D  # noqa: E402
import declaude_review as R  # noqa: E402
import fresh_eyes as F  # noqa: E402


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def diff_cli(cwd, *args):
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / "declaude_diff.py"), *args],
                          cwd=cwd, capture_output=True, text=True)


@pytest.mark.parametrize("a,b", [("It takes 40ms.", "It takes 90ms."), ("It is 2x faster.", "It is 9x faster."),
                                 ("Uses 8GB of memory.", "Uses 4GB of memory.")])
def test_number_with_unit_is_checked(a, b):
    assert [h for h in D.compare(a, b, set()) if h["class"] == "number"]


def test_git_mode_from_a_subdirectory(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "d.md").write_text("We measured 42 runs.\n")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "x")
    (tmp_path / "sub" / "d.md").write_text("We measured runs.\n")
    r = diff_cli(tmp_path / "sub", "--git", "d.md")
    assert r.returncode == 1 and "42" in r.stdout, r.stdout
    bad = diff_cli(tmp_path / "sub", "--git", "d.md", "--ref", "no-such-ref")
    assert bad.returncode == 2, bad.stdout


def test_pre_block_is_not_a_paragraph(tmp_path):
    slots = R.extract_html("<pre>code here. more code.</pre>\n<p>Real opening. Real closer.</p>")
    assert ("opening", "Real opening.") in slots


def test_tilde_fence_is_skipped():
    assert R.extract_markdown("~~~sh\n# not a header\n~~~\n\nOpening.\n") == [("opening", "Opening."), ("closer", "Opening.")]


def test_hook_sees_names_with_spaces_and_accents(tmp_path):
    (tmp_path / "my notes.md").write_text("Old text.\n")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "x")
    t0 = time.time() + 0.0
    time.sleep(1.1)
    t0 = time.time() - 0.5
    (tmp_path / "my notes.md").write_text("A completely rewritten paragraph of visible prose.\n")
    (tmp_path / "café guide.md").write_text("A brand new page with enough visible prose.\n")
    got = sorted(i["path"] for i in F.changed_in_repos(t0, [tmp_path]))
    assert got == ["café guide.md", "my notes.md"]


def run_in_cp1252(cwd, script, *args, stdin=None, **env):
    """Run a script the way Windows does through a pipe: stdio in cp1252, and a default encoding for files that is
    not UTF-8. On Windows the locale supplies the second; elsewhere the C locale does, once UTF-8 mode is off."""
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "LC_ALL": "C", **env}
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *args], cwd=cwd, input=stdin,
                          capture_output=True, env=env, check=False)


@pytest.mark.parametrize("script,args", [("declaude_review.py", ["--emit-prompt"]), ("declaude_lint.py", [])])
def test_output_is_utf8_in_a_cp1252_locale(tmp_path, script, args):
    r = run_in_cp1252(tmp_path, script, str(SCRIPTS.parent / "tests" / "sample-tics.md"), *args)
    assert not r.stderr, r.stderr.decode("utf-8", "replace")
    assert "—" in r.stdout.decode("utf-8")


def test_lint_reads_stdin_as_utf8_in_a_cp1252_locale(tmp_path):
    r = run_in_cp1252(tmp_path, "declaude_lint.py", "-", "--json", stdin="The cache — like the queue — is bounded.\n".encode())
    found = json.loads(r.stdout.decode("utf-8"))["hits"]
    assert any("—" in h["match"] for h in found), found


def test_packet_is_utf8_in_a_cp1252_locale(tmp_path):
    (tmp_path / "notes.md").write_text("The Álvarez data loads in under a second.\n", encoding="utf-8")
    r = run_in_cp1252(tmp_path, "fresh_eyes.py", "packet", "notes.md", FRESH_EYES_OUT=str(tmp_path / "out"))
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "Álvarez" in next((tmp_path / "out").glob("*.md")).read_text(encoding="utf-8")


def test_git_mode_reads_the_old_version_as_utf8_in_a_cp1252_locale(tmp_path):
    (tmp_path / "d.md").write_text("The “Álvarez” run took 42 hours.\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "x")
    (tmp_path / "d.md").write_text("The “Álvarez” run finished.\n", encoding="utf-8")
    r = run_in_cp1252(tmp_path, "declaude_diff.py", "--git", "d.md", "--json")
    lost = [h["token"] for h in json.loads(r.stdout.decode("utf-8"))["findings"]]
    assert any("42" in t for t in lost) and not any("lvarez" in t for t in lost), lost
    assert not r.stderr, r.stderr.decode("utf-8", "replace")


def test_git_mode_warns_when_the_old_version_is_not_utf8(tmp_path):
    text = "The “quick brown” run by José took 42 hours.\n"
    (tmp_path / "d.md").write_bytes(text.encode("cp1252"))
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "x")
    (tmp_path / "d.md").write_text(text, encoding="utf-8")
    r = run_in_cp1252(tmp_path, "declaude_diff.py", "--git", "d.md", "--json")
    assert "is not UTF-8" in r.stderr.decode("utf-8") and json.loads(r.stdout.decode("utf-8"))["findings"]


@pytest.mark.parametrize("script,args,closed", [
    ("fresh_eyes.py", ["hook"], "stdin"), ("declaude_lint.py", ["--help"], "stderr"), ("declaude_review.py", ["--help"], "stderr"),
    ("declaude_rank.py", ["--help"], "stderr"), ("declaude_diff.py", ["--help"], "stderr")])
def test_a_closed_stream_does_not_stop_the_script(tmp_path, script, args, closed):
    """Python sets a stream the caller closed to None; the hook in particular must still exit 0."""
    code = (f"import runpy, sys; sys.{closed} = None; sys.argv = {[script, *args]!r}; "
            f"runpy.run_path({str(SCRIPTS / script)!r}, run_name='__main__')")
    env = {**os.environ, "FRESH_EYES_LOG": str(tmp_path / "log.jsonl")}
    r = subprocess.run([sys.executable, "-B", "-c", code], cwd=tmp_path, capture_output=True, env=env, check=False)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
