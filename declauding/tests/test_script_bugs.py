"""declaude_diff, declaude_review and fresh_eyes on inputs they used to get wrong."""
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
