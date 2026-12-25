"""The re-save one-liner in SKILL.md's EXIF Caveat must bake the rotation in."""
import re
from pathlib import Path

from PIL import Image, ImageOps

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"


def test_documented_resave_bakes_exif(tmp_path):
    snippet = re.search(r"Re-save the source with EXIF baked in: `([^`]+)`",
                        SKILL.read_text(encoding="utf-8")).group(1)
    p = tmp_path / "my photo.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees for display
    Image.new("RGB", (40, 20)).save(p, exif=exif)

    exec(snippet, {"Image": Image, "ImageOps": ImageOps, "p": str(p)})

    assert Image.open(p).size == (20, 40)
