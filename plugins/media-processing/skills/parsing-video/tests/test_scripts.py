"""Offline tests for the parsing-video scripts; need ffmpeg and ffprobe."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def _ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _video(path, *extra):
    _ffmpeg("-f", "lavfi", "-i", "testsrc=d=2:s=320x240:r=25", *extra,
            "-pix_fmt", "yuv420p", str(path))


def _run(script, *args):
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


@pytest.mark.parametrize("name", ["clip[1]", "50%done"])
def test_contact_sheet_keeps_special_characters_in_name(tmp_path, name):
    plain = tmp_path / "plain.mp4"
    _video(plain)
    src = tmp_path / f"{name}.mp4"
    shutil.copy(plain, src)
    out = tmp_path / "out"
    result = _run("contact_sheet.py", src, "--grid", "2x2", "--output-dir", out)
    assert result.returncode == 0, result.stderr
    assert [p.name for p in out.iterdir()] == [f"{name}_sheet_01.png"]
    assert f"{name}_sheet_01.png" in result.stdout


def test_seams_when_audio_outlasts_video(tmp_path):
    clip = tmp_path / "long_audio.mp4"
    _video(clip, "-f", "lavfi", "-i", "sine=d=3")
    other = tmp_path / "other.mp4"
    _video(other)
    sheet = tmp_path / "seams.png"
    result = _run("seams.py", clip, other, "--out", sheet)
    assert result.returncode == 0, result.stderr
    assert sheet.exists()


@pytest.mark.parametrize("seconds, extra", [("2", ["--at", "1.99"]), ("0.04", ["--at", "0.02"]),
                                            ("0.04", [])])
def test_contact_sheet_reaches_the_last_frame(tmp_path, seconds, extra):
    clip = tmp_path / "clip.mp4"
    _ffmpeg("-f", "lavfi", "-i", f"testsrc=d={seconds}:s=320x240:r=25",
            "-pix_fmt", "yuv420p", str(clip))
    result = _run("contact_sheet.py", clip, "--grid", "1x1", *extra)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "clip_sheet_01.png").exists()
