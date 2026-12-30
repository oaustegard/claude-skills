"""Install the numeric dependencies on first use: plain pip, then --user, then --break-system-packages.

A routine's container is not composed by the claude-workspace boot, so nothing can be assumed installed.
"""
from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import subprocess
import sys

NEEDED = {"numpy": "numpy", "onnxruntime": "onnxruntime", "tokenizers": "tokenizers==0.23.3",
          "sklearn": "scikit-learn"}


def _unusable(mod):
    """Not installed, or a tokenizers 1.x, which removed the Tokenizer.encode that ettin.py calls."""
    if importlib.util.find_spec(mod) is None:
        return True
    return mod == "tokenizers" and int(importlib.metadata.version(mod).split(".")[0]) >= 1


def ensure():
    missing = [pkg for mod, pkg in NEEDED.items() if _unusable(mod)]
    if not missing:
        return []
    base = [sys.executable, "-m", "pip", "install", "-q", *missing]
    for extra in ([], ["--user"], ["--break-system-packages"]):
        if subprocess.run(base + extra, capture_output=True, text=True, check=False).returncode == 0:
            importlib.invalidate_caches()
            return missing
    raise RuntimeError(f"could not pip-install {missing}")
