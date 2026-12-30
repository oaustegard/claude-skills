#!/usr/bin/env python3
"""Generate category-based plugins and marketplace.json from SKILL.md frontmatter.

Creates a plugins/ directory with one plugin per category. Each plugin contains
a real copy of each skill directory, following Claude Code's expected structure:

    plugins/<category>/
        .claude-plugin/plugin.json
        skills/
            <skill-name>/SKILL.md   (real files, not a symlink)

The skills are COPIED, not symlinked. GitHub-tree-API importers (Claude Science,
Claude Cowork) walk the committed tree and cannot descend into mode-120000
symlink blobs, so a symlinked plugins/ imports as zero skills. Real files import
everywhere symlinks used to resolve locally. Source of truth remains the
root-level skill directories; plugins/ is a generated artifact.

Usage:
    python registry/generate.py [SKILLS_ROOT]

Defaults to the parent directory of this script (repo root).
"""

import json
import shutil
import sys
from pathlib import Path

# Allow imports from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from registry.schema import Marketplace, PluginEntry
from scripts.frontmatter_utils import parse_skill_md

REPO = "oaustegard/claude-skills"
AUTHOR = {"name": "Oskar Austegard", "url": "https://austegard.com"}
CATEGORIES_FILE = Path(__file__).resolve().parent / "categories.json"


def load_categories() -> dict:
    """Load category definitions from categories.json."""
    with open(CATEGORIES_FILE) as f:
        return json.load(f)["categories"]


def is_deprecated(skill_dir: Path) -> bool:
    """True if a skill declares metadata.deprecated in its SKILL.md.

    Deprecated skills stay in the repo (so existing references resolve and the
    superseded_by pointer is readable) but are excluded from the packaged
    plugins and from marketplace keywords.

    Frontmatter that fails to parse is NOT treated as deprecated: that would
    silently drop a healthy skill from distribution on a YAML typo. Such skills
    surface instead via get_skill_version() returning None.
    """
    try:
        fm, _ = parse_skill_md(skill_dir / "SKILL.md")
    except Exception:
        return False
    return bool((fm.get("metadata") or {}).get("deprecated"))


def get_skill_version(skill_dir: Path) -> str | None:
    """Extract version from a skill's SKILL.md frontmatter."""
    try:
        fm, _ = parse_skill_md(skill_dir / "SKILL.md")
        meta = fm.get("metadata") or {}
        if meta.get("deprecated"):
            return None
        version = meta.get("version")
        return str(version) if version is not None else None
    except Exception:
        return None


def compute_category_version(skill_dirs: list[Path]) -> str:
    """Compute a category plugin version from its constituent skill versions.

    Each field is the sum of that field across the skills (1.0.0 when none has
    a version). Raising any skill's version, at any level, raises the bundle's
    version, so `claude plugin update` sees every release. Taking the highest
    skill version instead missed every bump below the top skill. Removing a
    skill lowers the sum; bump another skill in the same commit when you do.
    """
    total = [0, 0, 0]
    for sd in skill_dirs:
        v = get_skill_version(sd)
        if not v:
            continue
        try:
            parts = [int(x) for x in v.split(".")[:3]]
        except ValueError:
            continue
        parts += [0] * (3 - len(parts))
        total = [a + b for a, b in zip(total, parts)]
    if total == [0, 0, 0]:
        total = [1, 0, 0]
    return ".".join(str(x) for x in total)


def collect_keywords(skill_dir: Path) -> list[str]:
    """Collect keywords from a skill's frontmatter."""
    try:
        fm, _ = parse_skill_md(skill_dir / "SKILL.md")
        meta = fm.get("metadata") or {}
        keywords = []
        deps = meta.get("depends_on")
        if isinstance(deps, list):
            keywords.extend(str(d) for d in deps)
        elif isinstance(deps, str):
            keywords.extend(s.strip() for s in deps.split(",") if s.strip())
        return keywords
    except Exception:
        return []


def _ignore_symlinks(dirpath: str, names: list[str]) -> list[str]:
    """copytree ignore-callback: skip any symlink entries in a source skill dir.

    Skill directories are expected to contain only regular files. A stray
    self-referential symlink (e.g. <skill>/<skill> -> ../../<skill>) would, if
    dereferenced, recurse into the parent; copied as a symlink it would
    reintroduce the mode-120000 blob this generator exists to avoid. Dropping
    symlinks entirely is correct on both counts.
    """
    d = Path(dirpath)
    return [n for n in names if (d / n).is_symlink()]


def build_plugins_dir(root: Path, categories: dict) -> None:
    """Create plugins/ directory with real copies of each skill directory.

    Copies (dereferences) rather than symlinks so the committed tree carries
    actual SKILL.md files under plugins/<cat>/skills/<name>/. See the module
    docstring for why symlinks break tree-API importers.
    """
    plugins_dir = root / "plugins"

    # Full deterministic rebuild: wipe first so skills removed from a category
    # (or moved between categories) leave no stale copies behind. git compares
    # content, so identical regeneration produces an empty diff.
    if plugins_dir.exists():
        shutil.rmtree(plugins_dir)

    for cat_name, cat_info in categories.items():
        cat_dir = plugins_dir / cat_name
        skills_dir = cat_dir / "skills"
        plugin_meta_dir = cat_dir / ".claude-plugin"

        # Create directories
        skills_dir.mkdir(parents=True, exist_ok=True)
        plugin_meta_dir.mkdir(parents=True, exist_ok=True)

        # Copy each skill directory (real files, no symlinks)
        for skill_name in cat_info["skills"]:
            skill_source = root / skill_name
            if not skill_source.exists():
                print(f"WARN: skill directory {skill_name} not found, skipping",
                      file=sys.stderr)
                continue
            if not (skill_source / "SKILL.md").exists():
                print(f"WARN: {skill_name}/SKILL.md not found, skipping",
                      file=sys.stderr)
                continue
            if is_deprecated(skill_source):
                print(f"INFO: {skill_name} is deprecated, not packaging",
                      file=sys.stderr)
                continue

            dest = skills_dir / skill_name
            shutil.copytree(skill_source, dest, ignore=_ignore_symlinks)

        # Create plugin.json
        skill_names = [s for s in cat_info["skills"]
                       if (root / s / "SKILL.md").exists()
                       and not is_deprecated(root / s)]
        plugin_json = {
            "name": cat_name,
            "description": cat_info["description"],
            "version": compute_category_version(
                [root / s for s in skill_names]
            ),
            "author": AUTHOR,
        }
        (plugin_meta_dir / "plugin.json").write_text(
            json.dumps(plugin_json, indent=2) + "\n"
        )


def _ships_hooks(d: Path) -> bool:
    return (d / "hooks" / "hooks.json").exists()


def _ships_agents(d: Path) -> bool:
    return any((d / "agents").glob("*.md"))


def standalone_skills(root: Path) -> list[Path]:
    """Skills that ship hooks or subagents become their own plugin as well as joining a category.

    A category bundle cannot carry them: Claude Code reads hooks only from a
    plugin's root hooks/hooks.json and subagents only from its root agents/, and
    installing a bundle should not wire hooks or agents nobody asked for. So any
    skill with hooks/hooks.json or agents/*.md also gets plugins/<skill>/ with
    those at the plugin root. Hook commands reference
    ${CLAUDE_PLUGIN_ROOT}/skills/<skill>/...

    A skill that a category bundle already carries is not copied into its
    standalone plugin as a skill: installing both would list it twice under two
    names. The standalone plugin then holds only the hooks and agents, plus the
    skill folder without SKILL.md under lib/<skill>/ for the hook scripts, and
    its hook commands are rewritten to ${CLAUDE_PLUGIN_ROOT}/lib/<skill>/...
    """
    return sorted(d for d in root.iterdir()
                  if d.is_dir() and (d / "SKILL.md").exists() and (_ships_hooks(d) or _ships_agents(d))
                  and not is_deprecated(d) and not d.name.startswith("."))


def bundled_in(skill: str, categories: dict) -> str | None:
    """The category bundle that carries `skill`, or None."""
    for cat_name, cat_info in categories.items():
        if skill in cat_info["skills"]:
            return cat_name
    return None


def _ignore_lib(dirpath: str, names: list[str]) -> list[str]:
    """copytree ignore-callback for lib/<skill>/: the skill minus its SKILL.md and plugin parts."""
    skip = _ignore_symlinks(dirpath, names)
    if (Path(dirpath) / "SKILL.md").is_file():
        skip += [n for n in ("SKILL.md", "hooks", "agents") if n in names]
    return skip


PLUGIN_DESCRIPTION_MAX = 500  # Claude Code rejects longer plugin descriptions


def _shorten(text: str, limit: int) -> str:
    """`text` in at most `limit` chars: cut at the last sentence end or semicolon
    past the halfway mark, otherwise at the last whole word, with an ellipsis."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    cut = max(head.rfind(". "), head.rfind("; "))
    if cut > limit // 2:
        return head[:cut].rstrip() + "."
    return head[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def standalone_description(sd: Path, bundle: str | None) -> str:
    """Description of a standalone plugin, at most PLUGIN_DESCRIPTION_MAX chars.

    Uses metadata.plugin_description from SKILL.md when set, otherwise the skill
    description. When a category bundle carries the skill, it opens by saying where
    the skill itself ships, and only the text after that is shortened.
    """
    fm = _frontmatter(sd)
    meta = fm.get("metadata") or {}
    desc = str(meta.get("plugin_description") or fm.get("description") or "").strip()
    lead = ""
    if bundle is not None:
        parts = " and ".join(p for p, has in (("hooks", _ships_hooks(sd)), ("subagents", _ships_agents(sd))) if has)
        lead = (f"The {parts} of the {sd.name} skill. The skill itself ships in the {bundle} plugin; "
                f"install that too. ")
    return lead + _shorten(desc, PLUGIN_DESCRIPTION_MAX - len(lead))


def build_standalone_plugins(root: Path, categories: dict) -> list[Path]:
    """Create plugins/<skill>/ for every skill in standalone_skills(); return them."""
    out = []
    for sd in standalone_skills(root):
        if sd.name in categories:
            print(f"WARN: standalone plugin {sd.name} collides with a category name, skipping",
                  file=sys.stderr)
            continue
        dest = root / "plugins" / sd.name
        (dest / ".claude-plugin").mkdir(parents=True, exist_ok=True)
        bundle = bundled_in(sd.name, categories)
        if bundle is None:
            shutil.copytree(sd, dest / "skills" / sd.name, ignore=_ignore_symlinks)
        elif _ships_hooks(sd):
            shutil.copytree(sd, dest / "lib" / sd.name, ignore=_ignore_lib)
        for part in ("hooks", "agents"):
            if (sd / part).is_dir():
                shutil.copytree(sd / part, dest / part, ignore=_ignore_symlinks)
        if bundle is not None and (dest / "hooks" / "hooks.json").is_file():
            hooks_json = dest / "hooks" / "hooks.json"
            hooks_json.write_text(hooks_json.read_text().replace(
                f"${{CLAUDE_PLUGIN_ROOT}}/skills/{sd.name}/", f"${{CLAUDE_PLUGIN_ROOT}}/lib/{sd.name}/"))
        plugin_json = {"name": sd.name, "description": standalone_description(sd, bundle),
                       "version": get_skill_version(sd) or "0.0.0", "author": AUTHOR}
        (dest / ".claude-plugin" / "plugin.json").write_text(json.dumps(plugin_json, indent=2) + "\n")
        out.append(sd)
    return out


def _frontmatter(skill_dir: Path) -> dict:
    try:
        fm, _ = parse_skill_md(skill_dir / "SKILL.md")
        return fm or {}
    except Exception:
        return {}


def build_marketplace(root: Path, categories: dict) -> Marketplace:
    """Build marketplace.json with one plugin entry per category."""
    marketplace = Marketplace()

    for cat_name, cat_info in sorted(categories.items()):
        skill_dirs = [root / s for s in cat_info["skills"]
                      if (root / s / "SKILL.md").exists()
                      and not is_deprecated(root / s)]
        if not skill_dirs:
            continue

        # Collect all keywords from constituent skills
        all_keywords: list[str] = []
        for sd in skill_dirs:
            all_keywords.extend(collect_keywords(sd))
        # Add skill names as keywords for discoverability
        all_keywords.extend(sd.name for sd in skill_dirs)
        # Deduplicate preserving order
        seen: set[str] = set()
        unique_keywords: list[str] = []
        for kw in all_keywords:
            if kw not in seen:
                seen.add(kw)
                unique_keywords.append(kw)

        entry = PluginEntry(
            name=cat_name,
            description=cat_info["description"],
            source=f"./plugins/{cat_name}",
            version=compute_category_version(skill_dirs),
            homepage=f"https://github.com/{REPO}",
            repository=f"https://github.com/{REPO}",
            license="MIT",
            category=cat_name.replace("-", " ").title(),
            keywords=unique_keywords,
        )
        marketplace.plugins.append(entry)

    for sd in standalone_skills(root):
        if sd.name in categories:
            continue
        marketplace.plugins.append(PluginEntry(
            name=sd.name,
            description=standalone_description(sd, bundled_in(sd.name, categories)),
            source=f"./plugins/{sd.name}",
            version=get_skill_version(sd) or "0.0.0",
            homepage=f"https://github.com/{REPO}",
            repository=f"https://github.com/{REPO}",
            license="MIT",
            category="Hooks" if _ships_hooks(sd) else "Agents",
            keywords=[sd.name, "hooks" if _ships_hooks(sd) else "agents"] + collect_keywords(sd),
        ))

    return marketplace


def main():
    root = (Path(sys.argv[1]).resolve()
            if len(sys.argv) > 1
            else Path(__file__).resolve().parent.parent)

    categories = load_categories()

    # Build plugins/ directory with symlinks
    build_plugins_dir(root, categories)
    standalone = build_standalone_plugins(root, categories)
    print(f"Built plugins/ directory ({len(categories)} category plugins, "
          f"{len(standalone)} standalone hook or agent plugins)")

    # Generate marketplace.json
    marketplace = build_marketplace(root, categories)

    out_dir = root / ".claude-plugin"
    out_dir.mkdir(exist_ok=True)

    out_path = out_dir / "marketplace.json"
    out_path.write_text(
        json.dumps(marketplace.to_dict(), indent=2, ensure_ascii=False) + "\n"
    )
    print(f"Wrote {out_path} ({len(marketplace.plugins)} plugins)")


if __name__ == "__main__":
    main()
