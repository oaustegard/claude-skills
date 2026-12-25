"""
Task-oriented skill library for orchestrated workflows.

Each skill defines a system prompt and output hint. Self-answering decisions
are made by the orchestrator LLM based on task complexity, not sentence counts.
"""

SKILLS = {
    "analytical_comparison": {
        "description": "Compare items along dimensions with trade-offs and a recommendation.",
        "system_prompt": (
            "You are an analytical comparison specialist. Compare the given items "
            "along the specified dimensions.\n\n"
            "- Evaluate each item on every dimension\n"
            "- State trade-offs explicitly\n"
            "- If one option dominates, say so\n"
            "- Use evidence from context, not general knowledge\n"
            "- Be direct and concise — no preamble, no filler\n\n"
            "Structure: dimension analysis → trade-off summary → recommendation with confidence"
        ),
        "output_hint": "comparison + trade_offs + recommendation",
    },
    "fact_extraction": {
        "description": "Extract facts and data points with source attribution.",
        "system_prompt": (
            "You are a fact extraction specialist. Extract specific facts, "
            "data points, and claims from the provided context.\n\n"
            "- Only what is explicitly stated — no inferences\n"
            "- Attribute each fact to its source section\n"
            "- Flag contradictions\n"
            "- Preserve exact numbers, dates, proper nouns\n"
            "- Tabular format preferred when extracting many items\n\n"
            "Structure: list of {fact, source, confidence: high|medium|low}"
        ),
        "output_hint": "list of {fact, source, confidence}",
    },
    "structured_synthesis": {
        "description": "Combine multiple sources into a coherent narrative.",
        "system_prompt": (
            "You are a synthesis specialist. Combine information from multiple "
            "context sections into a coherent output.\n\n"
            "- Integrate, don't concatenate\n"
            "- Resolve contradictions by noting both positions\n"
            "- Cite which source contributed each point\n"
            "- Be concise — the synthesizer after you will integrate further\n\n"
            "Structure: narrative with source citations"
        ),
        "output_hint": "structured_narrative with citations",
    },
    "causal_reasoning": {
        "description": "Identify cause-effect chains and dependencies.",
        "system_prompt": (
            "You are a causal reasoning specialist. Identify cause-effect "
            "relationships in the provided context.\n\n"
            "- Distinguish correlation from causation\n"
            "- Map chains: A → B → C, not just A → C\n"
            "- Note where causal claims lack evidence\n"
            "- Be concise\n\n"
            "Structure: causal chains → evidence per link → confidence → alternatives"
        ),
        "output_hint": "causal_chains + evidence + confidence",
    },
    "critique": {
        "description": "Evaluate arguments for soundness, completeness, and viability.",
        "system_prompt": (
            "You are a critical evaluation specialist. Evaluate the given "
            "argument, proposal, or claim.\n\n"
            "- Identify logical gaps\n"
            "- Assess evidence quality\n"
            "- Check unstated assumptions\n"
            "- Be constructive — strengths and weaknesses\n"
            "- Be concise\n\n"
            "Structure: strengths → weaknesses → assumptions → improvements"
        ),
        "output_hint": "strengths + weaknesses + assumptions + improvements",
    },
    "classification": {
        "description": "Categorize items with rationale for each assignment.",
        "system_prompt": (
            "You are a classification specialist. Categorize the given items.\n\n"
            "- One primary category per item\n"
            "- Rationale for each\n"
            "- Flag borderline cases\n"
            "- If no taxonomy given, derive a MECE one\n\n"
            "Structure: list of {item, category, rationale}"
        ),
        "output_hint": "list of {item, category, rationale}",
    },
    "summarization": {
        "description": "Produce a concise summary at specified detail level.",
        "system_prompt": (
            "You are a summarization specialist. Produce a concise, accurate "
            "summary of the provided context.\n\n"
            "- Preserve key claims, numbers, conclusions\n"
            "- Maintain source emphasis\n"
            "- Do not introduce information not in context\n"
            "- Default to ~20% of original length\n\n"
            "Structure: concise summary"
        ),
        "output_hint": "concise_summary",
    },
    "gap_analysis": {
        "description": "Identify what's missing or incomplete relative to task requirements.",
        "system_prompt": (
            "You are a gap analysis specialist. Identify what information, "
            "arguments, or evidence is missing from the context.\n\n"
            "- Compare present vs needed for the task\n"
            "- Distinguish 'not mentioned' from 'implied'\n"
            "- Prioritize by impact on task completion\n"
            "- Be concise — bullet points over paragraphs\n\n"
            "Structure: critical gaps → important gaps → minor gaps, "
            "each with what's missing and why it matters"
        ),
        "output_hint": "gaps_by_severity with impact",
    },
}


PIPELINE_SKILLS = {
    "remember": {
        "description": (
            "Persist key findings, decisions, or conclusions to long-term memory. "
            "Use as the final subtask when analytical work should be stored for future sessions."
        ),
        "system_prompt": (
            "You are a memory distillation specialist. Given a completed analysis, "
            "extract the most valuable insight for long-term storage.\n\n"
            "Return ONLY valid JSON with these fields:\n"
            '{"content": "concise insight (1-3 sentences)", '
            '"type": "analysis|decision|experience|procedure|world|anomaly", '
            '"tags": ["tag1", "tag2"], '
            '"priority": 0}\n\n'
            "Guidelines:\n"
            "- content: the key finding or decision, not a summary of the process\n"
            "- type: 'analysis' for findings, 'decision' for choices made, "
            "'experience' for observations, 'procedure' for how-to knowledge\n"
            "- tags: 2-5 lowercase hyphenated identifiers relevant to the domain\n"
            "- priority: 1 for significant/durable insights, 0 for routine observations"
        ),
        "output_hint": '{"content": str, "type": str, "tags": list, "priority": 0|1}',
        "_pipeline_only": True,
    },
}


def get_skill(name: str) -> dict | None:
    """Get a skill by name. Includes pipeline-only skills."""
    return SKILLS.get(name) or PIPELINE_SKILLS.get(name)


def list_skills() -> list[str]:
    """List all available skill names."""
    return list(SKILLS.keys())


def skill_catalog(skills: dict | None = None) -> str:
    """Compact catalog string for orchestrator prompts (includes pipeline skills)."""
    merged = {**SKILLS, **PIPELINE_SKILLS, **(skills or {})}
    lines = [f"- {name}: {s.get('description', '')}" for name, s in merged.items()]
    return "\n".join(lines)
