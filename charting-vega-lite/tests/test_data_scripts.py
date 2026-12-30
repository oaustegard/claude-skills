import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _strict(text):
    def bad(c):
        raise ValueError(f"not valid JSON: {c}")
    return json.loads(text, parse_constant=bad)


def _run(script, *args):
    p = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return _strict(p.stdout)


def _prepare(tmp_path, name, content):
    src = tmp_path / name
    src.write_text(content, encoding="utf-8")
    out = _run("prepare_data.py", src, "--output-dir", tmp_path)
    return _strict(Path(out["data_path"]).read_text())


def test_missing_values_are_null(tmp_path):
    src = tmp_path / "m.csv"
    src.write_text("city,sales,empty\na,1.5,\nb,,\n")
    assert _run("analyze_data.py", src)["sample_data"][1]["sales"] is None
    assert _prepare(tmp_path, "m.csv", "city,sales\na,1.5\nb,\n")[1]["sales"] is None


def test_json_dates_serialize(tmp_path):
    content = '[{"date": "2024-01-01", "v": 1.5}]'
    src = tmp_path / "d.json"
    src.write_text(content)
    assert _run("analyze_data.py", src)["sample_data"][0]["date"].startswith("2024-01-01")
    assert _prepare(tmp_path, "d.json", content)[0]["date"].startswith("2024-01-01")


def test_csv_dates_are_temporal(tmp_path):
    src = tmp_path / "t.csv"
    src.write_text("date,v\n2024-01-01,1.5\n2024-01-02,2.5\n")
    out = _run("analyze_data.py", src)
    assert out["fields"][0]["type"] == "temporal"
    assert "line" in [c["type"] for c in out["suggested_charts"]]


def test_prepare_header_only(tmp_path):
    assert _prepare(tmp_path, "e.csv", "a,b\n") == []


def test_prepare_keeps_float_values(tmp_path):
    rows = _prepare(tmp_path, "f.csv", "x,y\n0.1,16777217.0\n1234.567,2.5\n")
    assert [r["x"] for r in rows] == [0.1, 1234.567]
    assert rows[0]["y"] == 16777217.0


def test_few_distinct_integers_still_get_charts(tmp_path):
    src = tmp_path / "c.csv"
    src.write_text("city,sales\na,1\nb,2\nc,3\n")
    charts = _run("analyze_data.py", src)["suggested_charts"]
    assert {"type": "bar", "x": "city", "y": "sales"} in [
        {"type": c["type"], "x": c["encoding"].get("x"), "y": c["encoding"].get("y")} for c in charts]
