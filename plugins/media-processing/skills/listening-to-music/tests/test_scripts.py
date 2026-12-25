import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

for _m in ("librosa", "soundfile", "matplotlib", "music21", "verovio", "cairosvg"):
    pytest.importorskip(_m)

import numpy as np
import soundfile as sf

S = Path(__file__).resolve().parents[1] / "scripts"


def run(cwd, script, *args):
    p = subprocess.run(
        [sys.executable, str(S / script), *args], cwd=cwd, capture_output=True, text=True
    )
    return p.returncode, p.stdout + p.stderr


def events(path, evs, cycles, beats=4):
    path.write_text(json.dumps({"cycles": cycles, "beats": beats, "events": evs}))


@pytest.mark.parametrize("metre,beats", [("3/8", 1.5), ("7/8", 3.5)])
def test_read_score_odd_eighth_metre_keeps_bar_length(tmp_path, metre, beats):
    (tmp_path / "t.abc").write_text(f"X:1\nM:{metre}\nL:1/8\nK:C\nCDE|\n")
    rc, out = run(tmp_path, "read_score.py", "t.abc", "--out", "r.json")
    assert rc == 0, out
    assert json.loads((tmp_path / "r.json").read_text())["beats"] == beats
    rc, out = run(tmp_path, "score.py", "r.json", "--out", "s.png")
    assert rc == 0, out
    assert f"<beat-type>8</beat-type>" in (tmp_path / "s.musicxml").read_text()
    rc, out = run(tmp_path, "to_strudel.py", "r.json", "--out", "t.js")
    assert rc == 0, out


def test_read_score_keeps_same_named_parts_apart(tmp_path):
    import music21 as m21

    sc = m21.stream.Score()
    for n in ("C5", "C3"):
        p = m21.stream.Part()
        p.partName = "Piano"
        p.append(m21.note.Note(n, quarterLength=4))
        sc.insert(0, p)
    sc.write("musicxml", str(tmp_path / "d.musicxml"))
    rc, out = run(tmp_path, "read_score.py", "d.musicxml", "--out", "r.json")
    assert rc == 0, out
    ev = json.loads((tmp_path / "r.json").read_text())["events"]
    assert len({e["layer"] for e in ev}) == 2


def test_score_accepts_fractional_length_from_transcribe(tmp_path):
    events(tmp_path / "m.json", [{"layer": "bass", "t0": 0, "t1": 0.5, "midi": 40}], 1.7663)
    rc, out = run(tmp_path, "score.py", "m.json", "--out", "s.png")
    assert rc == 0, out


def test_transcribe_silence_says_why(tmp_path):
    sf.write(tmp_path / "z.wav", np.zeros((44100, 2)), 44100)
    rc, out = run(tmp_path, "transcribe.py", "z.wav", "--out", "m.json")
    assert rc != 0 and "ZeroDivisionError" not in out and "--bpm" in out


def test_clashes_no_notes(tmp_path):
    events(tmp_path / "n.json", [], 0)
    rc, out = run(tmp_path, "clashes.py", "n.json")
    assert rc == 0, out


def test_roughness_silent_take(tmp_path):
    sf.write(tmp_path / "z.wav", np.zeros((44100, 2)), 44100)
    rc, out = run(tmp_path, "roughness.py", "z.wav")
    assert rc == 0 and "median nan" in out, out


def test_spectrogram_out_without_extension_in_dotted_path(tmp_path):
    t = np.arange(44100) / 44100
    sf.write(tmp_path / "a.wav", 0.5 * np.sin(2 * np.pi * 440 * t), 44100)
    rc, out = run(tmp_path, "spectrogram.py", "a.wav", "--out", "./v1")
    assert rc == 0, out
    assert (tmp_path / "v1.npz").exists()


@pytest.mark.parametrize("code", ["silence", "const a = 1"])
def test_render_strudel_fails_when_nothing_plays(tmp_path, code):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    (tmp_path / "s.js").write_text(code)
    p = subprocess.run(
        ["node", str(S / "render_strudel.mjs"), "s.js", "--out", "s.wav", "--seconds", "2", "--no-samples"],
        cwd=tmp_path, capture_output=True, text=True, timeout=200,
    )
    assert p.returncode != 0, p.stdout + p.stderr
    assert "nothing played" in p.stderr
    assert not (tmp_path / "s.wav").exists()


def test_spectrogram_empty_wav_is_one_line(tmp_path):
    sf.write(tmp_path / "e.wav", np.zeros((0, 2)), 44100)
    rc, out = run(tmp_path, "spectrogram.py", "e.wav", "--out", "e.png")
    assert rc != 0 and len(out.strip().splitlines()) == 1 and "no samples" in out, out
