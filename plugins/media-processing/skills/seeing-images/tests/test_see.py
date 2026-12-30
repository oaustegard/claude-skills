import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import see  # noqa: E402


@pytest.fixture(autouse=True)
def out_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(see, "OUT_DIR", str(tmp_path))


def _save(tmp_path, img):
    path = tmp_path / "in é put.png"
    img.save(path)
    return str(path)


def test_palette_fewer_colors_than_requested(tmp_path):
    img = Image.new("RGB", (40, 40), (255, 255, 255))
    img.paste((255, 0, 0), (0, 0, 20, 40))
    colors = see.palette(_save(tmp_path, img), n=8)
    assert sorted(c["rgb"] for c in colors) == [(255, 0, 0), (255, 255, 255)]
    assert sum(c["pct"] for c in colors) == 100


def test_count_elements_ring_reports_ring_color(tmp_path):
    img = Image.new("RGB", (100, 100), (255, 255, 255))
    ImageDraw.Draw(img).ellipse([20, 20, 80, 80], outline=(255, 0, 0), width=5)
    found = see.count_elements(_save(tmp_path, img))
    assert [c["color"] for c in found] == [(255, 0, 0)]


def test_histogram_draws_value_255(tmp_path):
    out = see.histogram(_save(tmp_path, Image.new("RGB", (20, 20), (255, 255, 255))))
    vis = Image.open(out).convert("RGB")
    assert vis.width > 10 + 255 * 2
    assert vis.getpixel((10 + 255 * 2, 100)) != (30, 30, 30)


def test_grid_keeps_remainder_pixels(tmp_path):
    img = Image.new("RGB", (101, 101), (0, 0, 0))
    img.paste((255, 0, 0), (100, 0, 101, 101))
    img.paste((0, 255, 0), (0, 100, 100, 101))
    out = Image.open(see.grid(_save(tmp_path, img), labels=False)).convert("RGB")
    seen = {color for _, color in out.getcolors(maxcolors=100000)}
    assert {(255, 0, 0), (0, 255, 0)} <= seen


def test_missing_output_directory_is_created(tmp_path, monkeypatch):
    path = _save(tmp_path, Image.new("RGB", (10, 10)))
    monkeypatch.setattr(see, "OUT_DIR", str(tmp_path / "not" / "there"))
    assert Path(see.crop(path, (0, 0, 5, 5))).is_file()


@pytest.mark.parametrize("point", [(50, 5), (5, -1), (10, 0)])
def test_sample_outside_the_image_raises(tmp_path, point):
    path = _save(tmp_path, Image.new("RGB", (10, 10), (255, 255, 255)))
    with pytest.raises(ValueError, match="outside"):
        see.sample(path, [point])


def test_load_applies_exif_rotation(tmp_path):
    img = Image.new("RGB", (40, 20), (255, 255, 255))
    exif = Image.Exif()
    exif[274] = 6  # rotate 90 degrees clockwise to display
    path = tmp_path / "rotated.jpg"
    img.save(path, exif=exif)
    assert see._load(str(path)).size == (20, 40)


@pytest.mark.parametrize("mode, clear", [("RGBA", (0, 0, 0, 0)), ("LA", (0, 0))])
def test_load_puts_transparency_on_mid_gray(tmp_path, mode, clear):
    path = _save(tmp_path, Image.new(mode, (4, 4), clear))
    assert see._load(path).getpixel((0, 0)) == (128, 128, 128)
