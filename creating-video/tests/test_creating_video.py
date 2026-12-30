"""Offline tests: HTTP is stubbed; assembly runs real ffmpeg on tiny clips."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
pytest.importorskip("requests")
import assemble  # noqa: E402
import omni_generate  # noqa: E402
import veo_generate  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


class Resp:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body or {}, "x"

    def json(self):
        return self._body


def test_veo_cli_creates_its_out_dir(tmp_path, monkeypatch):
    p = tmp_path / "p.json"
    p.write_text("{}")
    monkeypatch.setattr(veo_generate, "generate", lambda *a, **k: {})
    monkeypatch.setattr(sys, "argv", ["veo", str(p), "--out", str(tmp_path / "new")])
    veo_generate._main()
    assert (tmp_path / "new" / "generate.log").exists()


def test_veo_rate_limit_is_waited_out(monkeypatch):
    monkeypatch.setattr(veo_generate.time, "sleep", lambda s: None)
    monkeypatch.setattr(veo_generate.requests, "request", lambda *a, **k: Resp(429))
    assert veo_generate._fire("g", {}, "m", "p", "16:9", None) == "__RATELIMIT__"


def test_omni_one_failed_scene_keeps_the_others(tmp_path, monkeypatch):
    def one(g, hdr, model, sid, *a, **k):
        if sid == "1":
            raise RuntimeError("HTTP 503")
        return sid, "v.mp4", "iid-2"

    monkeypatch.setattr(omni_generate, "gateway", lambda: ("g", {}))
    monkeypatch.setattr(omni_generate, "_generate_one", one)
    omni_generate.generate({"1": "a", "2": "b"}, tmp_path, log=lambda m: None)
    res = json.loads((tmp_path / "results.json").read_text())
    assert res["2"]["interaction_id"] == "iid-2" and res["1"]["path"] is None
    assert (tmp_path / "DONE").exists()


def test_omni_edit_keeps_the_requested_aspect(tmp_path, monkeypatch):
    seen = {}

    def req(method, url, hdr, **kw):
        seen.update(kw["json"])
        return Resp(400)

    monkeypatch.setattr(omni_generate, "gateway", lambda: ("g", {}))
    monkeypatch.setattr(omni_generate, "_req", req)
    monkeypatch.setattr(sys, "argv", ["omni", "--edit", "id", "redder", "--aspect", "9:16",
                                      "--out", str(tmp_path / "e.mp4")])
    omni_generate._main()
    assert seen["response_format"]["aspect_ratio"] == "9:16"


def clip(path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=64x36:d=3",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@needs_ffmpeg
def test_assemble_single_clip(tmp_path):
    c = clip(tmp_path / "my clip é.mp4")
    out = assemble.assemble([c], tmp_path / "out.mp4", beat=1.5, size="64:36")
    assert Path(out).stat().st_size > 0


@needs_ffmpeg
def test_assemble_overlay_with_apostrophe_and_colon(tmp_path):
    if not assemble._font():
        pytest.skip("no font")
    c = clip(tmp_path / "c.mp4")

    def frame(word):
        out = assemble.assemble([c, c], tmp_path / "o.mp4", beat=1.5, overlay_last=word,
                                overlay_at=0, size="640:360")
        return subprocess.run(["ffmpeg", "-v", "error", "-ss", "2", "-i", str(out), "-frames:v",
                               "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                              capture_output=True, check=True).stdout

    assert frame("DON'T: STOP") != frame("DONT STOP")


@needs_ffmpeg
def test_clips_shorter_than_the_beat_keep_their_length(tmp_path):
    clips = []
    for i in range(3):
        c = tmp_path / f"c{i}.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc=size=64x36:rate=25:duration=2.4", "-pix_fmt", "yuv420p",
                        str(c)], check=True)
        clips.append(c)
    out = assemble.assemble(clips, str(tmp_path / "o.mp4"), beat=5.0, xfade=0.5, size="64:36")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", out], capture_output=True, text=True)
    # each clip is 2.4 s less the 0.4 s skipped: 3 * 2.0 - 2 * 0.5
    assert float(r.stdout) == pytest.approx(5.0, abs=0.1)
