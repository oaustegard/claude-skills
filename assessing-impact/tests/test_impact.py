import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from impact import is_test_path


def test_suffix_named_test_files_are_tests():
    for path in ("pkg/auth_test.go", "auth_test.py", "web/a.test.ts", "a.spec.js", "test_a.py"):
        assert is_test_path(path), path
    for path in ("latest/contest.py", "inspector.py"):
        assert not is_test_path(path), path
