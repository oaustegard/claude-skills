import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from forge.glsl import normalize  # noqa: E402


@pytest.mark.parametrize("shadertoy", [False, True])
def test_block_commented_uniform_is_not_declared(shadertoy):
    src = "/*\nuniform float old;\n*/\nuniform float gain; // tail\n"
    out, _ = normalize(src, "frag", shadertoy)
    assert "float old" not in out
    assert "float gain;" in out


def test_qualified_and_listed_varyings_get_locations():
    out, _ = normalize("#version 300 es\nflat in int k;\nin vec2 a, b;\nout vec4 o;\n", "frag", False)
    decls = re.findall(r"layout\(location = (\d+)\) ((?:flat )?(?:in|out) \w+ \w+);", out)
    assert decls == [("0", "flat in int k"), ("1", "in vec2 a"), ("2", "in vec2 b"), ("0", "out vec4 o")]
