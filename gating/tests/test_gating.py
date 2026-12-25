"""Regression tests for scripts/gate.py and scripts/mutate.py."""
import io, subprocess, sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
from gate import Gate  # noqa: E402


def _mutate(tmp, *gate_cmd):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / "mutate.py"), "--target", "my subject.py",
         "--", *gate_cmd], cwd=tmp, capture_output=True, encoding="utf-8")


def test_crlf_target_is_restored_byte_for_byte(tmp_path):
    raw = b"# caf\xc3\xa9\r\nX = 1\r\n"
    (tmp_path / "my subject.py").write_bytes(raw)
    _mutate(tmp_path, sys.executable, "-c", "pass")
    assert (tmp_path / "my subject.py").read_bytes() == raw


def test_line_separator_in_comment_does_not_shift_the_mutation(tmp_path):
    (tmp_path / "my subject.py").write_text("# a\u2028b\nX = 1\n", encoding="utf-8")
    r = _mutate(tmp_path, sys.executable, "-c",
                "compile(open('my subject.py', encoding='utf-8').read(), 's', 'exec')")
    # X = 2 still compiles; a "kill" here means the wrong line was rewritten.
    assert "survived 1/1" in r.stdout, r.stdout + r.stderr


def test_double_dash_inside_the_gate_command_is_kept(tmp_path):
    (tmp_path / "my subject.py").write_text("X = 1\n")
    r = _mutate(tmp_path, sys.executable, "-c",
                "import sys; sys.exit(0 if '--' in sys.argv else 1)", "--")
    assert "BASELINE RED" not in r.stdout, r.stdout


def test_reach_counts_checks_that_share_a_label():
    g = Gate()
    g.stream = io.StringIO()
    g.check(True, "in range")
    g.check(True, "in range")
    g.known_bad("bad", rejected=True, covers=("in range",))
    g.coverage("x")
    assert g.report() == 0
    assert "reach: 2/2" in g.stream.getvalue()


def test_anchor_accepts_an_exact_published_zero():
    assert Gate().anchor("z", measured=0.0, published=0.0, rel_tol=1e-9, source="law")
    assert not Gate().anchor("z", measured=0.1, published=0.0, rel_tol=1e-9, source="law")
