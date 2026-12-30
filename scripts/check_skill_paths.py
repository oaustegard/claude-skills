#!/usr/bin/env python3
"""Fail when a skill hardcodes the side-load path of a specific skill.

A skill installed as a plugin lives under ~/.claude/plugins/.../skills/<name>/,
not /mnt/skills/user/<name>/. A SKILL.md or script that names
/mnt/skills/user/<name> works only where boot.sh or installing-skills
side-loaded that skill, and where both copies exist it silently runs the
side-loaded one. Skills refer to themselves through ${CLAUDE_SKILL_DIR} (in
markdown) or __file__ (in code), and find other skills with a locator that
looks next to themselves first. See the "Paths" section of AGENTS.md.

Rules, checked over every top-level skill folder (CHANGELOG.md excepted, since
it records history) and over the repository's CLAUDE.md and AGENTS.md:

  1. No `/mnt/skills/user/<name>`. A line, or the line above it, carrying
     `skill-paths: allow` is exempt; use it for text about the side-load layout
     itself, never for a path a command or import depends on.
  2. A skill whose files use ${CLAUDE_SKILL_DIR} carries the convention line
     in its SKILL.md, starting "Skill folder: `${CLAUDE_SKILL_DIR}`", so a
     reader who sees the variable unexpanded knows what it stands for.

Usage: python3 scripts/check_skill_paths.py [ROOT]   (exit 1 on any violation)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HARDCODED = re.compile(r"/mnt/skills/user/([A-Za-z0-9][A-Za-z0-9_.-]*)")
ALLOW = "skill-paths: allow"
SKILL_DIR_VAR = "${CLAUDE_SKILL_DIR}"
CONVENTION = "Skill folder: `${CLAUDE_SKILL_DIR}`"
SKIP_NAMES = {"CHANGELOG.md"}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv"}


def _text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:4096]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _files(folder: Path):
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.is_symlink() or p.name in SKIP_NAMES:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(folder).parts):
            continue
        yield p


def hardcoded_paths(path: Path, text: str) -> list[str]:
    """Rule 1: one message per line that names /mnt/skills/user/<name>."""
    out = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = HARDCODED.search(line)
        if not m:
            continue
        if ALLOW in line or (i > 0 and ALLOW in lines[i - 1]):
            continue
        out.append(f"{path}:{i + 1}: hardcoded side-load path /mnt/skills/user/{m.group(1)}")
    return out


def skill_folders(root: Path) -> list[Path]:
    return sorted(d for d in root.iterdir()
                  if d.is_dir() and not d.name.startswith(".")
                  and d.name != "plugins" and (d / "SKILL.md").is_file())


def check(root: Path) -> list[str]:
    problems: list[str] = []
    for name in ("CLAUDE.md", "AGENTS.md"):
        p = root / name
        if p.is_file() and (t := _text(p)) is not None:
            problems += hardcoded_paths(p.relative_to(root), t)
    for folder in skill_folders(root):
        uses_var = False
        for p in _files(folder):
            t = _text(p)
            if t is None:
                continue
            problems += hardcoded_paths(p.relative_to(root), t)
            uses_var = uses_var or SKILL_DIR_VAR in t
        if uses_var:
            skill_md = _text(folder / "SKILL.md") or ""
            if CONVENTION not in skill_md:
                problems.append(f"{folder.name}/SKILL.md: uses {SKILL_DIR_VAR} but lacks the "
                                f"convention line starting '{CONVENTION}'")
    return problems


def main(argv: list[str]) -> int:
    root = Path(argv[1] if len(argv) > 1 else Path(__file__).resolve().parent.parent)
    problems = check(root)
    for line in problems:
        print(line)
    if problems:
        print(f"\n{len(problems)} problem(s). Refer to a skill's own folder with {SKILL_DIR_VAR} "
              "(markdown) or __file__ (code), and to another skill with the locator in AGENTS.md "
              "under 'Paths'.", file=sys.stderr)
        return 1
    print(f"ok: no hardcoded skill paths in {len(skill_folders(root))} skills")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
