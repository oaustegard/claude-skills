import sys
import types
import urllib.error
import urllib.request
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import portrait_mode as pm  # noqa: E402


def _face(cx, cy, r=20):
    """478 mesh points with the face oval on a circle around (cx, cy)."""
    pts = [(cx, cy)] * 478
    for i, idx in enumerate(pm._FACE_OVAL):
        a = 2 * np.pi * i / len(pm._FACE_OVAL)
        pts[idx] = (int(cx + r * np.cos(a)), int(cy + r * np.sin(a)))
    return pts


def test_landmarks_without_annotations_make_a_target():
    zones = pm.build_zone_map(100, 100, landmarks=_face(50, 50))
    assert zones[50, 50] == pm.ZONE_TARGET


def test_second_face_target_is_kept():
    targets = [{"bbox": (20, 20, 60, 60), "label": "face"},
               {"bbox": (130, 20, 170, 60), "label": "face"}]
    zones = pm.build_zone_map(100, 200, focus_targets=targets,
                              landmarks=_face(40, 40))
    assert zones[40, 40] == pm.ZONE_TARGET
    assert zones[40, 150] == pm.ZONE_TARGET


def test_zone_simplification_does_not_leak_into_next_call(tmp_path, monkeypatch):
    label = np.zeros((100, 100), dtype=np.int32)
    label[20:80, 20:80] = 1
    values = {
        "quantize": {"label_img": label, "h": 100, "w": 100,
                     "centers": np.array([[0, 0, 0], [200, 200, 200]]),
                     "sorted_clusters": [(1, 3600)]},
        "detect_background": {"bg_clusters": set(), "bg_hex": "#000000"},
        "edge_map": {"edge_img": np.zeros((100, 100), dtype=np.uint8)},
    }
    pipeline = types.ModuleType("pipeline")
    pipeline.configure = lambda *a, **k: None
    for name in values:
        setattr(pipeline, name, name)

    class Flow:
        def __init__(self, gate):
            pass

        def run(self):
            pass

        def value(self, name):
            return values[name]

    flowing = types.ModuleType("flowing")
    flowing.Flow = Flow
    flowing.task = lambda **k: (lambda fn: fn)
    monkeypatch.setitem(sys.modules, "pipeline", pipeline)
    monkeypatch.setitem(sys.modules, "flowing", flowing)
    path = str(tmp_path / "a.png")
    cv2.imwrite(path, np.zeros((100, 100, 3), dtype=np.uint8))

    run = lambda **k: pm.portrait_mode(path, use_landmarks=False,
                                       focus_edges=[{"bbox": (0, 0, 100, 100)}], **k)[1]
    assert run(zone_simplification={pm.ZONE_EDGE: {"min_area": 100000}})["total"] == 0
    assert run()["total"] == 1


@pytest.mark.parametrize("helper", ["_get_face_landmarks", "_get_face_bbox"])
def test_model_download_failure_falls_back(helper, monkeypatch):
    mediapipe = types.ModuleType("mediapipe")
    tasks = types.ModuleType("mediapipe.tasks")
    python = types.ModuleType("mediapipe.tasks.python")
    python.vision = types.ModuleType("vision")
    for name, mod in [("mediapipe", mediapipe), ("mediapipe.tasks", tasks),
                      ("mediapipe.tasks.python", python)]:
        monkeypatch.setitem(sys.modules, name, mod)

    def offline(url, path):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlretrieve", offline)
    monkeypatch.setattr(pm.os.path, "exists", lambda p: False)
    monkeypatch.setattr(pm.os, "makedirs", lambda *a, **k: None)
    assert getattr(pm, helper)("unused.jpg") is None
