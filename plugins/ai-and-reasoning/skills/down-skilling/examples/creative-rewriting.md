# Creative Rewriting / Tone Adaptation

**Task type**: Generative with style constraints
**Related gaps**: [creative-generation](../gaps/creative-generation.md), [output-calibration](../gaps/output-calibration.md)

## Original request

"Rewrite this technical paragraph for a general audience blog post. Make it engaging but accurate."

## Prompt

```xml
<role>
You rewrite technical paragraphs for readers of a general-interest blog.
</role>

<task>
Rewrite the paragraph so that a reader with no technical background understands what the thing does
and why someone would want it.
</task>

<rules>
1. 80-120 words in one paragraph.
2. Open with a question or an everyday situation of at most 20 words.
3. Replace every technical term and product name with what it does. If a name has to stay, explain it
   in parentheses the first time.
4. Keep every number and every limitation the source gives. Add no number, benefit, example company or
   future plan that it does not give.
5. One comparison to everyday life at most, and it must not add a claim about the system.
6. End on the most useful fact in the source, not on a prediction or a summary.
7. Don't use em dashes, exclamation marks, "not just", "imagine", "seamless", "crucial",
   "revolutionary", "game-changing", "behind the scenes" or "in today's world".
8. Output the paragraph alone.
</rules>

<paragraph>
{{technical_paragraph}}
</paragraph>
```

## What the rules settle

- Rule 4 protects the limitation in the source (a manual step, a side effect, what a trial did not measure), which a cheerful rewrite is tempted to drop.
- Rule 6 stops the paragraph from closing with a claim about the future that the source does not make.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 27 of 32 runs passed on 4 paragraphs. Three misses were 2-4 words under 80, all at `low` effort, so use `medium` for a length range. Two explained a technical term in the sentence and not in parentheses, as rule 3 asks. Sonnet 5.6: 7 of 8. The checks cover length, banned words, unexplained terms, and whether the required facts and numbers are there. They do not catch every small addition: some passing texts added a phrase such as "lets the business add capacity". Nobody scored how engaging the text is, so read a few.
