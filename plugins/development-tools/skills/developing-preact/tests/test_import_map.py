"""`import { html } from 'htm/preact'` needs a module that exports html."""
import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
FILES = ["SKILL.md", "assets/boilerplate.html", "references/preact-v10-guide.md", "scripts/vendor.sh"]


@pytest.mark.parametrize("name", FILES)
def test_htm_preact_maps_to_the_preact_binding(name):
    vendor = (SKILL / "scripts" / "vendor.sh").read_text()
    targets = re.findall(r'"htm/preact": "\./vendor/([^"]+)"', (SKILL / name).read_text())
    assert targets
    for target in targets:
        assert re.search(r'fetch_npm_file "htm" "\$HTM_VER" \\\n\s+"preact/index\.module\.js" "%s"'
                         % re.escape(target), vendor), target
