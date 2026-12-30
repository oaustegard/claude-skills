import subprocess
import sys
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from load_checkpoint import load_checkpoint  # noqa: E402

BASE = torch.arange(6, dtype=torch.float32).reshape(2, 3)


@pytest.mark.parametrize("tensor", [
    torch.tensor([1.5, -2.0], dtype=torch.bfloat16),
    torch.tensor([3, -4], dtype=torch.int64),
    torch.tensor([3, -4], dtype=torch.int32),
    BASE.t(),
    BASE[:, 1],
], ids=["bfloat16", "int64", "int32", "transposed", "column"])
def test_values_match_torch(tmp_path, tensor):
    path = tmp_path / "ck.pth"
    torch.save({"w": tensor}, path)
    assert load_checkpoint(str(path))["w"].tolist() == tensor.float().tolist()


def test_cli_save_without_npz_suffix(tmp_path):
    torch.save({"w": BASE}, tmp_path / "ck.pth")
    run = subprocess.run(
        [sys.executable, str(SCRIPTS / "load_checkpoint.py"), "ck.pth", "--save", "out"],
        cwd=tmp_path, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert (tmp_path / "out.npz").exists()
