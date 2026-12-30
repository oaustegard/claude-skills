---
name: finding-skills
description: Discover and load skills on demand from /mnt/skills/user/. Use when you need a capability but don't know which skill provides it, when the session's skill list shows names only and you need a full description, or when you want to list the catalog. Its script has three commands, list (names only), search (rank by name/description match against a query), and show (emit the full SKILL.md for a named skill).
metadata:
  version: 0.1.3
---

# Finding Skills

Skill folder: `${CLAUDE_SKILL_DIR}`. Paths that begin with it point into this skill's own files. If you see CLAUDE_SKILL_DIR unexpanded (in a reference file, or when this file was read without Claude Code loading it as a skill), it stands for the folder this SKILL.md was read from.

Skills on disk at `/mnt/skills/user/` are a catalog — too expensive to preload as descriptions in every session's context. This skill is the on-demand accessor, analogous to Anthropic's ToolSearch for MCP tools.

## Usage

```bash
PY=${CLAUDE_SKILL_DIR}/scripts/skills.py

# List every skill by name (cheap, ~1.4KB)
python3 "$PY" list

# Search by keyword — ranks name matches above description matches
python3 "$PY" search "adversarial review"

# Load the full SKILL.md of a specific skill
python3 "$PY" show challenging
```

`show` fills in the `CLAUDE_SKILL_DIR` placeholder of the SKILL.md it prints with that skill's real folder, since a SKILL.md read this way never goes through Claude Code's substitution.

## When to reach for this

- You have a task where a skill might help but no obvious name comes to mind → `search <keywords>`
- The session start listed names only and you want the description of a candidate → `show <name>`
- You want catalog breadth before picking an approach → `list`

## Pattern

1. `search "<what you want to do>"` — get 3–10 ranked candidates
2. `show <top-pick>` — read its SKILL.md
3. Follow the SKILL.md's instructions (which may point at `scripts/`, `references/`, etc.)

Stop at step 1 if none of the candidates fit — don't shoehorn an unrelated skill onto the task.

## Ranking

- Exact match on skill name: 100
- Substring match on skill name: 10
- Substring match in description: 1 per match (multiple hits compound)

Case-insensitive throughout. Results sorted high-to-low, ties broken by name.

## Output format

- `list`: one skill name per line
- `search`: tab-separated `<name>\t<description (truncated to 200 chars)>`, one per line
- `show`: raw SKILL.md contents to stdout; exit 1 with a stderr message if not found

All three are line-oriented so they compose with `grep`, `head`, etc.
