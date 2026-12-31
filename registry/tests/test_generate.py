"""Tests for registry/generate.py: standalone hook/agent plugins never duplicate a bundled skill."""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load_generate():
    # A booted Muninn container puts another `scripts` package on sys.path
    # (remembering's); generate.py needs this repo's.
    sys.path[:] = [p for p in sys.path if "remembering" not in p]
    for mod in [m for m in sys.modules if m == "scripts" or m.startswith("scripts.")]:
        del sys.modules[mod]
    sys.path.insert(0, str(REPO))
    spec = importlib.util.spec_from_file_location("generate", REPO / "registry" / "generate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gen = _load_generate()


def _skill(root: Path, name: str, hooks: bool = False, agent: bool = False) -> None:
    d = root / name
    (d / "scripts").mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Does {name}.\nmetadata:\n  version: 1.2.3\n---\n# {name}\n")
    (d / "scripts" / "hook.py").write_text("print('hi')\n")
    if hooks:
        (d / "hooks").mkdir()
        cmd = f'python3 "${{CLAUDE_PLUGIN_ROOT}}/skills/{name}/scripts/hook.py"'
        (d / "hooks" / "hooks.json").write_text(json.dumps(
            {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": cmd}]}]}}))
    if agent:
        (d / "agents").mkdir()
        (d / "agents" / "helper.md").write_text("---\nname: helper\ndescription: x\n---\nHelp.\n")


def _build(root: Path, categories: dict) -> None:
    gen.build_plugins_dir(root, categories)
    gen.build_standalone_plugins(root, categories)


def test_bundled_hook_skill_gets_hooks_only_plugin(tmp_path):
    _skill(tmp_path, "hooked-skill", hooks=True)
    _build(tmp_path, {"cat": {"description": "c", "skills": ["hooked-skill"]}})
    sp = tmp_path / "plugins" / "hooked-skill"
    assert not (sp / "skills").exists()
    assert (sp / "lib" / "hooked-skill" / "scripts" / "hook.py").is_file()
    assert not (sp / "lib" / "hooked-skill" / "SKILL.md").exists()
    assert not (sp / "lib" / "hooked-skill" / "hooks").exists()
    cmd = json.loads((sp / "hooks" / "hooks.json").read_text())["hooks"]["Stop"][0]["hooks"][0]["command"]
    assert cmd == 'python3 "${CLAUDE_PLUGIN_ROOT}/lib/hooked-skill/scripts/hook.py"'
    meta = json.loads((sp / ".claude-plugin" / "plugin.json").read_text())
    assert "ships in the cat plugin" in meta["description"] and meta["author"]["name"]
    assert (tmp_path / "plugins" / "cat" / "skills" / "hooked-skill" / "SKILL.md").is_file()


def test_unbundled_hook_skill_keeps_its_skill(tmp_path):
    _skill(tmp_path, "lone-skill", hooks=True)
    _build(tmp_path, {"cat": {"description": "c", "skills": []}})
    sp = tmp_path / "plugins" / "lone-skill"
    assert (sp / "skills" / "lone-skill" / "SKILL.md").is_file()
    assert "/skills/lone-skill/" in (sp / "hooks" / "hooks.json").read_text()


def test_bundled_agent_skill_ships_agents_only(tmp_path):
    _skill(tmp_path, "agent-skill", agent=True)
    _build(tmp_path, {"cat": {"description": "c", "skills": ["agent-skill"]}})
    sp = tmp_path / "plugins" / "agent-skill"
    assert (sp / "agents" / "helper.md").is_file()
    assert not (sp / "skills").exists() and not (sp / "lib").exists()


def test_live_catalogue_lists_each_skill_once(tmp_path):
    """Generate the real catalogue into a copy and check no SKILL.md name appears in two plugins."""
    root = tmp_path / "repo"
    shutil.copytree(REPO, root, ignore=shutil.ignore_patterns(".git", "plugins", "node_modules", "__pycache__"),
                    symlinks=True)
    _build(root, gen.load_categories())
    seen: dict[str, str] = {}
    for skill_md in sorted((root / "plugins").glob("*/skills/*/SKILL.md")):
        name, plugin = skill_md.parent.name, skill_md.parents[2].name
        assert name not in seen, f"{name} ships in both {seen[name]} and {plugin}"
        seen[name] = plugin
    assert len(seen) > 50, "too few skills generated; the enumeration is broken"
    for hooks_json in (root / "plugins").glob("*/hooks/hooks.json"):
        plugin = hooks_json.parents[1]
        for rel in __import__("re").findall(r'\$\{CLAUDE_PLUGIN_ROOT\}/([^"\\\s]+)' , hooks_json.read_text()):
            assert (plugin / rel).exists(), f"{plugin.name}: hook command names missing file {rel}"


def test_category_version_rises_with_any_skill_bump(tmp_path):
    def bundle(versions):
        dirs = []
        for i, v in enumerate(versions):
            d = tmp_path / f"v{len(list(tmp_path.iterdir()))}-{i}"
            d.mkdir()
            (d / "SKILL.md").write_text(f"---\nname: s{i}\ndescription: x\nmetadata:\n  version: {v}\n---\n")
            dirs.append(d)
        return tuple(int(x) for x in gen.compute_category_version(dirs).split("."))
    base = bundle(["2.11.0", "0.3.1", "1.9.4"])
    assert bundle(["2.11.0", "0.3.2", "1.9.4"]) > base   # patch below the top skill
    assert bundle(["2.11.0", "0.3.1", "1.10.0"]) > base  # minor bump resets patch
    assert bundle(["2.11.0", "0.3.1", "2.0.0"]) > base   # major bump resets minor


def _description_skill(root: Path, name: str, description: str, extra: str = "") -> Path:
    d = root / name
    (d / "agents").mkdir(parents=True)
    (d / "agents" / "helper.md").write_text("---\nname: helper\ndescription: x\n---\nHelp.\n")
    (d / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\nmetadata:\n  version: 1.0.0\n{extra}---\n# {name}\n")
    return d


def test_long_standalone_description_fits_and_keeps_the_install_note(tmp_path):
    limit = gen.PLUGIN_DESCRIPTION_MAX
    long_text = "Sorts one kind of text from another. " * 40
    d = _description_skill(tmp_path, "long-skill", long_text)
    alone, bundled = gen.standalone_description(d, None), gen.standalone_description(d, "cat")
    assert len(alone) <= limit and alone.endswith("another.")
    assert len(bundled) <= limit and bundled.endswith("another.")
    assert "ships in the cat plugin; install that too." in bundled


def test_standalone_description_without_a_sentence_end_cuts_at_a_word(tmp_path):
    d = _description_skill(tmp_path, "run-on", "word " * 300)
    desc = gen.standalone_description(d, None)
    assert len(desc) <= gen.PLUGIN_DESCRIPTION_MAX and desc.endswith("word…")


def test_plugin_description_overrides_the_skill_description(tmp_path):
    d = _description_skill(tmp_path, "override", "Long text.", extra="  plugin_description: Short text.\n")
    assert gen.standalone_description(d, None) == "Short text."


def test_live_plugin_descriptions_fit(tmp_path):
    marketplace = gen.build_marketplace(REPO, gen.load_categories())
    too_long = {p.name: len(p.description) for p in marketplace.plugins
                if len(p.description) > gen.PLUGIN_DESCRIPTION_MAX}
    assert not too_long
