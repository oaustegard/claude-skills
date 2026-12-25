"""Which files count as source, test, or skipped is judged relative to the repo root."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import claims  # noqa: E402
import totality_lint as tl  # noqa: E402

TEST = 'import pytest\nfrom {mod} import CODES\n\n@pytest.mark.parametrize("c", ["a", "b"])\ndef test_x(c):\n    """invariant: all codes work."""\n'


def make(root, src_name):
    (root / "tests").mkdir(parents=True)
    (root / f"{src_name}.py").write_text('CODES = ("a", "b", "c")\n')
    (root / "tests" / "test_x.py").write_text(TEST.format(mod=src_name))


@pytest.mark.parametrize("parent,src", [("build", "mod"), ("p", "latest_codes"), ("p", "contest_rules")])
def test_sampled_domain_is_found(tmp_path, parent, src):
    root = tmp_path / parent / "repo"
    make(root, src)
    assert [f.kind for f in tl.scan(root)[0]] == ["sampled-domain"]
    assert claims.inventory(root)[2]["registries"] == 1


def test_top_level_tests_dir_holds_no_registries(tmp_path):
    make(tmp_path, "mod")
    (tmp_path / "tests" / "helpers.py").write_text('FIXTURE = ("x", "y", "z")\n')
    assert tl.scan(tmp_path)[1]["registries"] == 1
