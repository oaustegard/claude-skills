"""SKILL.md's code blocks must find the bundled stopword files from any working directory."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_stopword_paths_resolve_from_another_directory(tmp_path):
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    code = "\n".join(re.findall(r"```(?:bash|python)\n(.*?)```", text, re.S))
    paths = re.findall(r"[^\s'\"(]*assets/stopwords_\w+\.txt", code)
    assert paths
    for path in paths:
        real = path.replace("${CLAUDE_SKILL_DIR}", str(ROOT))
        run = subprocess.run([sys.executable, "-c", "import sys; open(sys.argv[1])", real],
                             cwd=tmp_path, capture_output=True)
        assert run.returncode == 0, path
