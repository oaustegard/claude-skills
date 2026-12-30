"""score_of must not let a non-finite score lead the archive."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evolve import Run  # noqa: E402


def test_non_finite_scores_count_as_zero():
    r = Run.__new__(Run)
    r.pr = {"score_key": "combined_score", "score_max": None}
    for v in (float("nan"), float("inf")):
        assert r.score_of({"combined_score": v}) == 0.0
