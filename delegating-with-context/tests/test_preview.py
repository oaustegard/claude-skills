import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import preview  # noqa: E402


def test_finds_transcript_for_cwd_with_dots_and_underscores(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    # Claude Code names the project dir by replacing every non-alphanumeric with '-'.
    d = tmp_path / ".claude" / "projects" / "-home-u-my-app--spokes-x-y"
    d.mkdir(parents=True)
    (d / "s.jsonl").write_text("{}\n")
    assert preview.current_transcript("/home/u/my_app/.spokes/x y") == str(d / "s.jsonl")
