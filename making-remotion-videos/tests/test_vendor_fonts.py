"""Offline tests for vendor_fonts.py: curl is mocked."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import vendor_fonts  # noqa: E402

CSS = """/* latin */
@font-face {
  font-family: 'DM Sans';
  font-style: normal;
  font-weight: 400;
  src: url(https://fonts.gstatic.com/x.woff2) format('woff2');
}
"""


@pytest.fixture
def run(monkeypatch, tmp_path):
    def fake(cmd, **kw):
        if "-o" in cmd:
            Path(cmd[cmd.index("-o") + 1]).write_bytes(b"font")
        return subprocess.CompletedProcess(cmd, 0, stdout=CSS)

    monkeypatch.setattr(vendor_fonts.subprocess, "run", fake)
    monkeypatch.chdir(tmp_path)

    def go(*argv):
        monkeypatch.setattr(sys, "argv", ["vendor_fonts.py", *argv])
        vendor_fonts.main()

    return go


@pytest.mark.parametrize("out, url", [
    (None, "fonts/DMSans-normal-0.woff2"),
    ("public/type faces", "type faces/DMSans-normal-0.woff2"),
])
def test_static_file_path_follows_out(run, capsys, out, url):
    run("DM Sans", *(["--out", out] if out else []))
    assert f'staticFile("{url}")' in capsys.readouterr().out


def test_no_matching_subset_is_an_error(run):
    with pytest.raises(SystemExit) as e:
        run("DM Sans", "--subset", "japanese")
    assert "japanese" in str(e.value)
