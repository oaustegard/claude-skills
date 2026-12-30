"""Line ranges, signatures and directory skipping."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pytest

import engine


def extract(lang: str, code: str):
    tree = engine._get_parser(lang).parse(code.encode())
    return {s.name: s for s in engine.extract_symbols(tree, code.encode(), "t", lang)}


def test_go_grouped_types_get_their_own_lines():
    syms = extract("go", "package p\n\ntype (\n\tA struct {\n\t\tx int\n\t}\n\tB int\n)\n\ntype C int\n")
    assert {n: (s.line, s.end_line) for n, s in syms.items()} == {"A": (4, 6), "B": (7, 7), "C": (10, 10)}


@pytest.mark.parametrize("ret", ["[u8; 4]", "()", "*const u8", "impl Iterator<Item = u8>",
                                 "Box<dyn Fn()>", "fn(u8) -> u8", "!"])
def test_rust_return_type_is_in_the_signature(ret):
    syms = extract("rust", f"pub fn f(x: u8) -> {ret} {{ todo!() }}\n")
    assert syms["f"].signature == f"(x: u8) -> {ret}"


def test_egg_info_directories_are_skipped(tmp_path):
    (tmp_path / "pkg.egg-info").mkdir()
    egg = tmp_path / "pkg.egg-info" / "a.py"
    egg.write_text("def a():\n    pass\n")
    (tmp_path / "b.py").write_text("def b():\n    pass\n")
    cache = engine.CodeCache()
    cache.scan(str(tmp_path), use_cache=False)
    assert list(cache.files) == ["b.py"]
    before = cache._fingerprint(str(tmp_path))
    egg.write_text("changed_and_longer = 1000000\n")
    assert cache._fingerprint(str(tmp_path)) == before
