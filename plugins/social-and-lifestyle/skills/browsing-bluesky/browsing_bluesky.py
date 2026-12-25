"""The import name SKILL.md documents; the folder's hyphen keeps it from being a package name."""
import importlib.util as _util
from pathlib import Path as _Path

_spec = _util.spec_from_file_location("_browsing_bluesky_bsky", _Path(__file__).parent / "scripts" / "bsky.py")
_bsky = _util.module_from_spec(_spec)
_spec.loader.exec_module(_bsky)
globals().update({n: v for n, v in vars(_bsky).items() if not n.startswith("_")})
