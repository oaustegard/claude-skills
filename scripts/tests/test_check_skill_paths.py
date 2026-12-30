"""Tests for scripts/check_skill_paths.py."""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("check_skill_paths", REPO / "scripts" / "check_skill_paths.py")
csp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(csp)

CONVENTION_LINE = ("Skill folder: `${CLAUDE_SKILL_DIR}`. Commands in this skill start there.\n")


def _skill(root: Path, name: str, body: str, **files: str) -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: x\n---\n# {name}\n{body}\n")
    for rel, text in files.items():
        p = d / rel.replace("__", "/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return d


def test_flags_hardcoded_self_path_in_skill_md(tmp_path):
    _skill(tmp_path, "alpha", "python3 /mnt/skills/user/alpha/scripts/run.py")
    problems = csp.check(tmp_path)
    assert len(problems) == 1 and "alpha/SKILL.md:6" in problems[0]


def test_flags_cross_skill_path_in_script(tmp_path):
    _skill(tmp_path, "alpha", "ok", scripts__run_py="sys.path.insert(0, '/mnt/skills/user/beta/scripts')\n")
    assert any("alpha/scripts/run_py" in p and "/mnt/skills/user/beta" in p for p in csp.check(tmp_path))


def test_allow_marker_same_line_or_line_above(tmp_path):
    _skill(tmp_path, "alpha",
           "Side-loads land in /mnt/skills/user/my-skill/ <!-- skill-paths: allow -->\n"
           "<!-- skill-paths: allow -->\n/mnt/skills/user/other-skill/SKILL.md")
    assert csp.check(tmp_path) == []


def test_directory_level_and_glob_mentions_pass(tmp_path):
    _skill(tmp_path, "alpha", "Installs into /mnt/skills/user and searches /mnt/skills/*/beta and /mnt/skills/user/*/scripts/")
    assert csp.check(tmp_path) == []


def test_changelog_and_generated_plugins_are_ignored(tmp_path):
    _skill(tmp_path, "alpha", "ok", CHANGELOG_md="was /mnt/skills/user/alpha/x\n")
    (tmp_path / "alpha" / "CHANGELOG_md").rename(tmp_path / "alpha" / "CHANGELOG.md")
    _skill(tmp_path / "plugins" / "cat" / "skills", "alpha", "/mnt/skills/user/alpha/x")
    assert csp.check(tmp_path) == []


def test_skill_dir_variable_requires_convention_line(tmp_path):
    _skill(tmp_path, "alpha", "python3 ${CLAUDE_SKILL_DIR}/scripts/run.py")
    _skill(tmp_path, "beta", CONVENTION_LINE + "python3 ${CLAUDE_SKILL_DIR}/scripts/run.py")
    _skill(tmp_path, "gamma", "plain", references__use_md="python3 ${CLAUDE_SKILL_DIR}/scripts/x.py\n")
    problems = csp.check(tmp_path)
    assert sorted(p.split("/")[0] for p in problems) == ["alpha", "gamma"]


def test_repo_root_instruction_files_are_checked(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("sys.path.append('/mnt/skills/user/invoking-gemini/scripts')\n")
    assert csp.check(tmp_path) == ["CLAUDE.md:1: hardcoded side-load path /mnt/skills/user/invoking-gemini"]


def test_live_catalogue_is_clean():
    """Every skill in this repository, enumerated from the tree, passes."""
    assert csp.skill_folders(REPO), "no skills found; the enumeration is broken"
    assert csp.check(REPO) == []
