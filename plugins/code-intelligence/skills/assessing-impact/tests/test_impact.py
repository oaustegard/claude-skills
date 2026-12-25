import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from impact import is_test_path


def test_suffix_named_test_files_are_tests():
    for path in ("pkg/auth_test.go", "auth_test.py", "web/a.test.ts", "a.spec.js", "test_a.py"):
        assert is_test_path(path), path
    for path in ("latest/contest.py", "inspector.py"):
        assert not is_test_path(path), path


def test_closed_stdout_pipe_is_quiet(tmp_path):
    body = "def target():\n    pass\n" + "".join(f"def f{i}():\n    target()  # {'x' * 100}\n" for i in range(2000))
    (tmp_path / "m.py").write_text(body)
    script = Path(__file__).resolve().parent.parent / "scripts" / "impact.py"
    p = subprocess.Popen([sys.executable, str(script), str(tmp_path), "target", "--json"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    p.stdout.readline()
    p.stdout.close()
    err = p.stderr.read()
    p.wait()
    assert "BrokenPipeError" not in err, err
