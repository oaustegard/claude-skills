import importlib.util
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
if "inspecting_skills" not in sys.modules:
    _spec = importlib.util.spec_from_file_location(
        "inspecting_skills", SKILL / "__init__.py", submodule_search_locations=[str(SKILL)])
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules["inspecting_skills"] = _mod
    _spec.loader.exec_module(_mod)
import inspecting_skills as ins


def _skill(root, name, files):
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\n---\n")
    for rel, text in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    return d


def test_listed_skills_are_importable(tmp_path):
    _skill(tmp_path, "only-scripts-pkg", {"scripts/__init__.py": "", "scripts/a.py": ""})
    ins.setup_skill_path(tmp_path)
    for s in ins.list_importable_skills():
        ins.skill_import(s["name"])


def test_signature_keeps_positional_only_defaults():
    syms = ins.extract_symbols("def g(x=1, /, y=2): pass\ndef h(a, b=1, /): pass", "m").symbols
    assert [s.signature for s in syms] == ["(x = 1, /, y = 2)", "(a, b = 1, /)"]


def test_simple_package_is_discovered_and_indexed(tmp_path):
    _skill(tmp_path, "simple-skill", {"__init__.py": "def hello(): pass\n"})
    registry = ins.generate_registry(tmp_path)
    module = registry["skills"]["simple-skill"]["modules"][0]
    assert [s["name"] for s in module["symbols"]] == ["hello"]


def test_skill_import_finds_registered_skill(tmp_path):
    d = _skill(tmp_path, "elsewhere", {"__init__.py": "V = 7\n"})
    (tmp_path / "root").mkdir()
    ins.setup_skill_path(tmp_path / "root")
    ins.register_skill("my-registered-skill", d)
    assert ins.skill_import("my-registered-skill").V == 7
