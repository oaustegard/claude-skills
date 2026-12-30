"""ensure_ocr.sh with every system tool stubbed: nothing is installed."""
import os, subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "ensure_ocr.sh"


def test_underscore_language_codes_map_to_hyphenated_apt_packages(tmp_path):
    for name, body in {"tesseract": "printf 'List:\\neng\\n'", "gs": "", "pngquant": "",
                       "pdftotext": "", "python3": "", "ocrmypdf": "echo 0", "pip": "",
                       "apt-get": 'echo "$@" > "$APT_LOG"'}.items():
        stub = tmp_path / name
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755)
    log = tmp_path / "apt.log"
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", APT_LOG=str(log))
    subprocess.run(["sh", str(SCRIPT), "chi_sim"], env=env, check=True, capture_output=True)
    assert log.read_text().split()[-1] == "tesseract-ocr-chi-sim"
