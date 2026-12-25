"""Runs the reader printed in SKILL.md."""
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"


def test_attr_filter_matches_booleans_as_written_in_the_export(tmp_path):
    code = re.search(r"## The reader\n\n```python\n(.*?)\n```", SKILL.read_text(encoding="utf-8"), re.S).group(1)
    reader = tmp_path / "read_agent_log.py"
    reader.write_text(code, encoding="utf-8")
    rec = {"timeUnixNano": "1", "eventName": "dom.change", "body": {"stringValue": "é"},
           "attributes": [{"key": "dom.checked", "value": {"boolValue": True}}]}
    log = tmp_path / "agent log.json"
    log.write_text(json.dumps({"resourceLogs": [{"scopeLogs": [{"logRecords": [rec]}]}]}), encoding="utf-8")

    def run(*args):
        return subprocess.run([sys.executable, str(reader), str(log), *args],
                              capture_output=True, text=True, check=True).stdout

    assert "dom.change" in run("--attr", "dom.checked=true")
    assert run("--attr", "dom.checked=false") == ""
    assert "dom.change" in run("--pages") or "1 records" in run("--pages")
