# Chains of Inference

**What Haiku 5.5 does**: It follows chains without help. It found the answer at the end of 4, 8, 12 and
20 linked facts ("the landlord of the deputy of the doctor of...") among 100 facts in 29 of 32 runs,
answering with the name alone. A supply-chain question with unstated dependencies and dates was right
in 8 of 8.

**What to write**: The question, and the output you need. If you need an intermediate result, ask for
it as a named field that holds a fact. The supply-chain question asked whether a pump would reach a dam in
time, with parts that depend on each other:

```
Output a JSON object with "resin_runs_out", "gaskets_made", "gaskets_at_lier", "pump_built", "pump_at_odda"
(dates) and "in_time" (true or false).
```

That worked in 8 of 8 runs, and so did the plain question. The fields let code check each date.

**Don't ask for a list of its steps.** With a "steps" field for the names reached along a 20-link chain,
7 of 8 calls came back as refusals: the safeguard read the request as asking for the model's private
reasoning (`reasoning_extraction`). At 4 to 12 links the same wording was never refused, so a short test
does not show it. Anthropic's
[list of triggers](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/reference/categories#reasoning-extraction)
names `<reasoning>` and scratchpad sections, `reasoning`, `thinking` and `trace` fields, and examples
that show reasoning in tags. Ask for the evidence behind the answer, or a short explanation.

When a chain has to be right every time, split it into calls and check each result.
