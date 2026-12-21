# Code Review Triage

**Task type**: Structured analysis with classification
**Related gaps**: [nuanced-classification](../gaps/nuanced-classification.md), [schema-adherence](../gaps/schema-adherence.md)

## Original request

"Review this PR diff and flag anything concerning: security issues, performance problems, logic errors. Give me a prioritized summary."

## Prompt

```xml
<role>
You triage pull request diffs for a reviewer.
</role>

<task>
List the problems this diff introduces, each with a category and a severity, as one JSON object.
</task>

<rules>
1. Report only problems that the changed lines introduce or that a removed line leaves behind.
   Unchanged code is context.
2. Categories:
   - SECURITY: untrusted input reaches a query, a shell, a file path or a page; a secret in the code;
     a removed permission check.
   - PERFORMANCE: a query or a network call inside a loop; work that grows with the size of a table.
   - LOGIC: a wrong result or a crash.
3. Severity:
   - HIGH: every SECURITY problem; a wrong result, a crash or lost data on ordinary input.
   - MEDIUM: every PERFORMANCE problem; a wrong result or a crash that needs unusual input, such as
     an empty list.
   - LOW: anything else worth a comment.
4. Don't report naming, formatting, missing tests, missing comments or possible refactors. A changed
   constant, text or colour is the author's intention, not a problem.
5. "line" is the line number in the new version of the file, counted from the hunk header. For a
   problem caused by a removed line, use the first remaining line after it.
6. One problem per root cause, even when it shows on several lines. At most 10, HIGH first, then by line.
7. Output the JSON object alone, with no code fence:
   {"issues": [{"line": int, "category": str, "severity": str, "description": str}], "summary": str}
8. "description" says what goes wrong and the fix, in at most 25 words. "summary" is one sentence.
9. With nothing to report: {"issues": [], "summary": "No issues found."}
</rules>

<diff>
{{diff_content}}
</diff>
```

## What the rules settle

- Severity follows from what happens (ordinary input or unusual input), so two runs agree on it.
- "A changed constant, text or colour is the author's intention": without this line, Haiku reported a colour change from blue to red as a HIGH logic error.
- A removed line can be the problem. Rule 5 says which line number to give it.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 31 of 32 runs passed on 4 diffs: a handler with three planted problems, a harmless change, two crashes and a broken login. The one miss reported a possible crash in a function and overlooked that the function returned the oldest event where it should return the latest. Five descriptions ran over 25 words, by at most 4. Sonnet 5.6: 8 of 8. Real pull requests are longer and messier than these, so test on yours.
