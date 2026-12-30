#!/bin/bash
# Run ydata-profiling analysis
# Usage: analyze.sh <datafile> [minimal|full] [html|json|both]

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DATAFILE="$1"
MODE="${2:-minimal}"  # default: minimal
FORMAT="${3:-html}"   # default: html

VENV_PYTHON="${VENV_PYTHON:-/home/claude/.venvs/exploring-data/bin/python}"
OUTPUT_DIR="${OUTPUT_DIR:-/mnt/user-data/outputs}"

if [ ! -f "$VENV_PYTHON" ]; then
    echo "Error: ydata-profiling not installed"
    echo "Run: bash $SCRIPT_DIR/install_ydata.sh"
    exit 1
fi

if [ ! -f "$DATAFILE" ]; then
    echo "Error: File not found: $DATAFILE"
    exit 1
fi

# Set minimal flag
if [ "$MODE" = "minimal" ]; then
    MINIMAL_FLAG="True"
else
    MINIMAL_FLAG="False"
fi

# Determine what to generate
GENERATE_HTML="false"
GENERATE_JSON="false"

if [ "$FORMAT" = "json" ]; then
    GENERATE_JSON="true"
elif [ "$FORMAT" = "both" ]; then
    GENERATE_HTML="true"
    GENERATE_JSON="true"
else
    # Default: HTML + always generate JSON for potential Claude analysis
    GENERATE_HTML="true"
    GENERATE_JSON="true"
fi

# Generate report
# Values go in as arguments, so quotes in a filename are not read as Python
"$VENV_PYTHON" - "$DATAFILE" "$OUTPUT_DIR" "$MINIMAL_FLAG" "$GENERATE_HTML" "$GENERATE_JSON" << 'PYEOF'
import sys
from pathlib import Path
from ydata_profiling import ProfileReport
import pandas as pd

datafile, outdir, minimal_flag, gen_html, gen_json = sys.argv[1:]
filepath = Path(datafile)
suffix = filepath.suffix.lower()

# Load data
if suffix == '.csv':
    df = pd.read_csv(filepath)
elif suffix == '.xlsx':
    df = pd.read_excel(filepath)
elif suffix == '.json':
    df = pd.read_json(filepath)
elif suffix == '.parquet':
    df = pd.read_parquet(filepath)
elif suffix == '.tsv':
    df = pd.read_csv(filepath, sep='\t')
else:
    print(f"Unsupported format: {filepath.suffix}")
    sys.exit(1)

# Generate profile
minimal = minimal_flag == "True"
profile = ProfileReport(df, minimal=minimal, title=f"EDA: {filepath.name}")

# Output files
output_dir = Path(outdir)
html_path = output_dir / "eda_report.html"
json_path = output_dir / "eda_report.json"

# Generate requested outputs
if gen_html == "true":
    profile.to_file(html_path)
    print(f"✓ HTML report: {html_path}")

if gen_json == "true":
    profile.to_file(json_path)
    print(f"✓ JSON report: {json_path}")

# Print summary
print(f"\nDataset: {len(df):,} rows × {len(df.columns)} columns")
print(f"Mode: {'Minimal' if minimal else 'Full'} analysis")
PYEOF
