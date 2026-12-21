# Haiku 4.5: the example-heavy method

Read this only when the target is Haiku 4.5. For Haiku 5.5 and Sonnet 5.6, follow the
"Writing the Prompt" section of [SKILL.md](../SKILL.md).

On Haiku 4.5, examples matter more than any other part of the prompt. When rules and examples
conflict it follows the examples, and when rules are ambiguous it extrapolates from the examples. A prompt with 800 tokens of rules and 3,000 tokens of examples beat one with 2,000 tokens
of rules and 500 of examples almost every time. Keep instructions and rules to about 800 tokens,
make examples at least twice that, and bound the reasoning ("Think in 3-5 steps, then give your
answer").

## Minimum Example Count: 4

Generate **4-7 diverse examples** per distilled prompt. Fewer than 4 is
under-investing. The marginal cost of each example is negligible compared
to the reliability improvement. Use this distribution:

| # | Role | Purpose |
|---|------|---------|
| 1 | **Typical case** | The most common, straightforward input. Establishes the baseline pattern. |
| 2 | **Second typical variant** | A different but common input — varies length, domain, or structure from #1. Prevents Haiku from over-fitting to a single pattern. |
| 3 | **Edge case** | Unusual but valid input: empty fields, very long text, special characters, boundary conditions, ambiguous phrasing. |
| 4 | **Negative case (tagged BAD/GOOD pair)** | For tasks where Haiku could output something plausible-but-wrong (rewriting, summarization, NL→command, anything that rewards confident specificity), include an example pair tagged "BAD output:" and "GOOD output:" that demonstrates the *specific* failure mode you want to prevent for this task — invented architecture details, invented CLI flags, invented numbers, etc. A generic "bad output" example is much less effective than one that names the failure category Haiku is most likely to fall into. |
| 5+ | **Tricky/boundary cases** | Inputs near decision boundaries where Haiku is most likely to fail. The cases you'd use for a test suite. |

**Why the second typical case matters:** With only one typical example,
Haiku may latch onto incidental features of that example (its length,
word choice, domain). A second typical case from a different angle shows
Haiku which features are task-relevant and which are coincidental.

## When the input could be abstract: model the silence

Some tasks (rewriting, summarization, voice/register editing,
explanation-from-source) take inputs where the source content is
*itself* abstract — marketing copy, vague descriptions, high-level
summaries. These tasks are uniquely prone to a failure mode where
Haiku invents concrete details that *sound right for the domain* but
aren't in the source.

**Symptom:** an output that confidently mentions specifics — algorithm
names, technology choices, percentile numbers, version comparisons —
not present in the input.

**Fix:** include an example pair where the input is genuinely abstract
and the output **explicitly acknowledges what is unspecified**, rather
than filling the gap with plausible-sounding inferences. Pattern:

```xml
<example>
<input>
"We're excited to release our new search backend. We think it's a
massive upgrade over the old one."
</input>
<output>
New search backend released. The announcement does not specify the
underlying changes — whether they affect indexing, ranking, query
parsing, or operational characteristics is not stated.
</output>
<reasoning>
The source provides only one factual claim ("released") and one
unverifiable claim ("upgrade"). The output stays at the source's
level of abstraction and explicitly names the categories of
information the source omits, rather than inventing plausible
specifics (algorithm changes, performance numbers, technology names).
</reasoning>
</example>
```

Pair this with the tagged BAD/GOOD negative example (row 4 in the
distribution table above) that demonstrates the exact invention you
want to prevent. On a rewriting task, a prompt whose example outputs
contained facts missing from their inputs led Haiku 4.5 to invent
technical details in 19 of 20 rewrites. With examples built on this
pattern it did so in 0 of 5.

## Example Sizing Guidance

| Task processing... | Recommended example budget |
|---------------------|---------------------------|
| Short inputs (<500 tokens) | 1,500-2,500 tokens of examples (4-5 examples) |
| Medium inputs (500-4K tokens) | 2,500-4,000 tokens of examples (4-6 examples) |
| Long inputs (4K-8K tokens) | 3,000-5,000 tokens of examples (5-7 examples) |

After 7 examples the marginal benefit drops sharply unless the task has a very large classification
space.

## API settings

`model: claude-haiku-4-5`. If your requests send `anthropic-version: 2023-06-01`, set
`temperature: 0` for deterministic tasks or `0.3` for creative ones. If they send `2026-10-21`, leave
`temperature` out, because that version rejects it with a 400.
