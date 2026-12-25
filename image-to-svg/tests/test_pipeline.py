import sys
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pipeline as p  # noqa: E402


def _image(path, h=60, w=90):
    img = np.random.RandomState(0).randint(0, 255, (h, w, 3)).astype(np.uint8)
    cv2.imwrite(str(path), img)
    return str(path)


@pytest.mark.parametrize("name", ["missing.png", "empty.png"])
def test_unreadable_source_says_so(tmp_path, name):
    (tmp_path / "empty.png").write_bytes(b"")
    with pytest.raises(FileNotFoundError, match="Cannot read"):
        p.image_to_svg(str(tmp_path / name))


def test_override_does_not_leak_into_next_call(tmp_path):
    src = _image(tmp_path / "a.png")
    p.configure(src, precision=0)
    p.configure(src)
    assert "precision" not in p._cfg


def test_batch_applies_each_variants_smooth(tmp_path, monkeypatch):
    src = _image(tmp_path / "a.png")
    seen = []
    monkeypatch.setattr(p, "_im_smooth", lambda s, spec: seen.append(spec) or s)
    p.image_to_svg_batch(src, [
        {"name": "raw", "K": 4},
        {"name": "smooth", "K": 4, "smooth": "oilpaint"},
    ])
    assert seen == [None, "oilpaint"]


def test_very_wide_image(tmp_path):
    src = _image(tmp_path / "wide.png", h=3, w=2400)
    svg, _ = p.image_to_svg(src, K=4)
    assert svg.startswith("<svg")
