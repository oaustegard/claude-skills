"""Run SKILL.md's export shell blocks, in order, against a sandboxed /home/claude and /mnt."""
import re
import subprocess
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"


def test_blocks_run_in_order_from_a_fresh_workspace(tmp_path):
    blocks = re.findall(r"```bash\n(.*?)```", SKILL.read_text(encoding="utf-8"), re.S)
    # instructions, list uploads, copy uploads (the zip step needs `zip`, left out)
    script = "set -e\n" + "".join(blocks[:3])
    for real, sub in (("/home/claude", "home"), ("/mnt/user-data/uploads", "up")):
        script = script.replace(real, str(tmp_path / sub))
    (tmp_path / "home").mkdir()
    (tmp_path / "up").mkdir()
    (tmp_path / "up" / "my notes ü.md").write_text("hi", encoding="utf-8")

    run = subprocess.run(["bash", "-c", script], capture_output=True, text=True)

    assert run.returncode == 0, run.stderr
    assert (tmp_path / "home" / "project-export" / "my notes ü.md").read_text() == "hi"
