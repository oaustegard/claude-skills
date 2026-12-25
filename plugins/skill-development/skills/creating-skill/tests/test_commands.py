"""Commands in SKILL.md must not assume a script at a path outside the skill."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_outside_scripts_are_reached_through_a_variable():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for block in re.findall(r"```bash\n(.*?)```", text, re.S):
        for script in re.findall(r"python3?\s+(\S+\.py)", block):
            assert script.startswith(('"$', "$")), script
