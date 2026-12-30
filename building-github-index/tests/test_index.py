"""Symbol extraction and path descriptions; no network."""
import io
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import github_index as g  # noqa: E402
import pk_index as pk  # noqa: E402

SRC = "# éééééééé\ndef alpha(): pass\n@dec\nclass Beta: pass\n"


def test_symbols_after_non_ascii_and_decorated():
    pytest.importorskip("tree_sitter_language_pack")
    assert g.extract_code_symbols(SRC, "py") == {"description": "alpha, Beta"}
    parser = pk.get_parser("python")
    assert pk.extract_py_symbols(SRC.encode(), parser) == ["alpha", "Beta"]


def test_root_readme_has_a_description():
    assert g.description_from_path("README.md") == "README"
    assert g.description_from_path("my_dir/index.md") == "My Dir"


def test_pk_root_files_are_listed_under_root(tmp_path, monkeypatch):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        data = b"# Title\n"
        info = tarfile.TarInfo("o-r-sha/README.md")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    monkeypatch.setattr(pk, "fetch_tarball", lambda *a: buf.getvalue())
    out = tmp_path / "pk.md"
    pk.process_repo("o", "r", output=str(out))
    assert "## root/" in out.read_text()
