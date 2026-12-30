# Close Calls Between Labels

**What Haiku 5.5 does**: It assigns the label it finds most natural. On 12 inputs that sit between two
labels, a prompt with only the task, the labels and the schema got 59 of 96 right.

**What to write**: One rule for each pair of labels that an input could fall between. With those, it got
96 of 96, and 176 of 176 on inputs written later.

```
Speed, slowness, freezing and crashing are PERFORMANCE, not UX.
Harsh criticism of a piece of writing, including saying its author should lose the job, is APPROVED.
```

- Rules that leave the boundary open are not a substitute. A set that included "When uncertain between
  APPROVED and FLAGGED, choose FLAGGED" got 65 of 96.
- List topics in priority order and say "the first that fits", so an input with two topics has one
  answer.
- Define a severity by what happened ("one person locked out", "the work still gets done"), and say that
  tone does not change it.
- Add an AMBIGUOUS or OTHER label only when something downstream handles it. This was not measured.

Examples: [content-moderation](../examples/content-moderation.md),
[data-extraction](../examples/data-extraction.md),
[text-classification](../examples/text-classification.md).
