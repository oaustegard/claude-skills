# optimizing-skills

Disciplined, validation-gated revision of an existing skill so each edit is a measured improvement rather than a guess. Use when editing, revising, or tuning a skill that already exists and there is evidence it underperforms (observed failures, drift, complaints) — invoke by name, or have versioning-skills / creating-skill defer to it before applying edits. Not for authoring a brand-new skill from scratch (use creating-skill) or one-off prose.

`scripts/skill_loop.py` runs a rewrite loop: a target model tries the skill on practice tasks, a stronger model edits the skill from the failures, and held-out tasks decide whether the new version ships. It needs Claude Code and a command that can grade a result.

The loop follows [acumen](https://arxiv.org/abs/2612.27552) (Badia-i-Mompel et al., 2026), which refines a skill from agents' failures on training tasks and scores it on held-out ones. In the paper, skills optimized with Claude Fable 5.1 raised mean held-out success across seven models from 54% without a skill to 93%. This script is a smaller version for one target model, with no separate validation split. Its own test results are in [`downskill-agent-skill`](https://github.com/oaustegard/experiments/tree/main/downskill-agent-skill).

Distilled from [SkillOpt](https://arxiv.org/abs/2605.23904) (microsoft/SkillOpt): a held-out check set, a two-tier `best`/`candidate` validation gate (ship only on a strict improvement), bounded edits, failure-first reflection, impact ranking, a protected core, and `remember()`-backed cross-revision memory — the discipline kept, the training harness dropped.
