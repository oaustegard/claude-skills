"""summarize_insights / visualize_findings against the JSON shapes their producers emit."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from summarize_insights import extract_insights, format_for_claude
from visualize_findings import _from_large

# Shape of ydata-profiling 4.18 JSON: correlations is {"auto": [row, ...]},
# rows in the same (sorted) order as their keys.
YDATA = {
    "table": {"n": 10, "n_var": 3},
    "variables": {
        "zed": {"type": "Categorical", "n_distinct": 2},
        "flag": {"type": "Boolean", "n_distinct": 2},
        "alpha": {"type": "Categorical", "n_distinct": 2},
    },
    "correlations": {"auto": [
        {"alpha": 1.0, "flag": 0.1, "zed": 0.9},
        {"alpha": 0.1, "flag": 1.0, "zed": 0.2},
        {"alpha": 0.9, "flag": 0.2, "zed": 1.0},
    ]},
}


def _write(tmp_path):
    import json
    p = tmp_path / "eda report.json"
    p.write_text(json.dumps(YDATA))
    return p


def test_categorical_and_boolean_columns_are_listed(tmp_path):
    md = format_for_claude(extract_insights(_write(tmp_path)))
    for name in ("zed", "flag", "alpha"):
        assert f"**{name}**: 2 unique values" in md


def test_auto_correlations_are_reported(tmp_path):
    corr = extract_insights(_write(tmp_path))["patterns"]["correlations"]
    assert corr == [{"var1": "alpha", "var2": "zed", "correlation": 0.9}]


def test_large_profile_row_count():
    # profile_large.py --json writes "rows"
    assert _from_large({"file": "f.csv", "rows": 7, "columns": []})["n_rows"] == 7
