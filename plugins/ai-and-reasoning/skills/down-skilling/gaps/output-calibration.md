# Length and Shape of the Answer

**What Haiku 5.5 does**: Without a limit it writes long. "Should a three-person startup use
Kubernetes?" got 259-337 words, and "explain what a DNS TTL is to a new support hire" got 325-456 with
headings and bold text. A question with a one-line answer got one, at most 33 words. It did not add a
preamble such as "Sure!" in any run.

**What to write**: The range, the shape, and how the text starts and ends.

```
Use 60-80 words. The first word is Yes or No. End with the one condition that would change the answer.
Use 80-120 words of plain prose.
```

At `medium` effort, 12 of 12 runs fit rules like these.

**Effort matters.** At `low`, Haiku misses ranges, mostly by going over:

| Range | Outside it at `low` | Outside it at `medium` |
|---|---|---|
| 80-120 words, an explanation | 4 of 4 (122 to 142 words) | 0 of 4 |
| 60-90 words, a summary | 10 of 16 (1 to 5 over) | 1 of 16 |
| 80-120 words, a rewrite of a short paragraph | 3 of 16 (2 to 4 under) | 0 of 16 |

Use `medium` for a range. If you have to run at `low`, ask for less than your real maximum (not measured).

An exact count is easier for it than a range: see [counting-enumeration](counting-enumeration.md).
