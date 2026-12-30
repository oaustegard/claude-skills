"""Offline tests for the business-card scripts; the API call is stubbed."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import extract_cards  # noqa: E402


def test_null_field_is_blank_not_the_word_none(tmp_path, monkeypatch):
    tile = tmp_path / "t.png"
    tile.write_bytes(b"x")
    reply = json.dumps({"cards": [{"name": "José", "phone": None}]})
    monkeypatch.setattr(extract_cards, "call_haiku", lambda *args: reply)
    rows = extract_cards.process_tile({"sheet": "s", "tile": str(tile)}, "k", "p", "m")
    assert rows[0]["phone"] == ""


def _prep(monkeypatch, *args):
    pytest.importorskip("cv2")
    import prep_cards

    monkeypatch.setattr(sys, "argv", ["prep_cards.py", *map(str, args)])
    prep_cards.main()
    return prep_cards


def _sheet(path):
    pil = pytest.importorskip("PIL.Image")
    im = pil.new("RGB", (400, 300), (90, 90, 90))
    im.paste((240, 240, 240), (20, 20, 220, 130))
    im.save(path)


def test_sheets_sharing_a_stem_do_not_overwrite_each_other(tmp_path, monkeypatch):
    src = tmp_path / "in"
    src.mkdir()
    _sheet(src / "sheet.jpg")
    _sheet(src / "sheet.png")
    out = tmp_path / "out"
    _prep(monkeypatch, src, "--out", out, "--tiles", "1x1")
    manifest = json.loads((out / "manifest.json").read_text())
    assert len({m["tile"] for m in manifest}) == 2
    assert len({m["sheet"] for m in manifest}) == 2


def test_uppercase_extensions_are_not_skipped(tmp_path, monkeypatch):
    for name in ("a.WEBP", "b.TIF", "c.Jpg", "d.png"):
        _sheet(tmp_path / name)
    out = tmp_path / "out"
    _prep(monkeypatch, tmp_path, "--out", out, "--tiles", "1x1")
    manifest = json.loads((out / "manifest.json").read_text())
    assert sorted(m["sheet"] for m in manifest) == ["a", "b", "c", "d"]


def test_no_deglare_applies_in_grid_mode(tmp_path, monkeypatch):
    cv2 = pytest.importorskip("cv2")
    src = tmp_path / "s.png"
    _sheet(src)
    out = tmp_path / "out"
    _prep(monkeypatch, src, "--out", out, "--rows", "1", "--cols", "1", "--no-deglare")
    crop = json.loads((out / "manifest.json").read_text())[0]["crop"]
    assert (cv2.imread(crop) == cv2.imread(str(src))).all()


def test_unreadable_heic_says_to_convert_it(tmp_path, monkeypatch, capsys):
    src = tmp_path / "sheet.heic"
    src.write_bytes(b"\x00\x00\x00\x18ftypheic")
    _prep(monkeypatch, src, "--out", tmp_path / "out")
    assert "convert it to JPEG or PNG" in capsys.readouterr().err
