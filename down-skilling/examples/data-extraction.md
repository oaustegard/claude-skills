# Structured Data Extraction

**Task type**: Classification + extraction to schema
**Related gaps**: [nuanced-classification](../gaps/nuanced-classification.md), [schema-adherence](../gaps/schema-adherence.md)

## Original request

"Parse these customer feedback comments and extract the key themes."

## Prompt

```xml
<role>
You are a customer feedback analyst that categorizes comments.
</role>

<task>
Read each comment. Extract: sentiment, theme, one-sentence summary.
Output a JSON array.
</task>

<rules>
1. Sentiment: POSITIVE | NEGATIVE | MIXED | NEUTRAL
   - POSITIVE: satisfaction, praise, or gratitude
   - NEGATIVE: frustration, complaint, or disappointment
   - MIXED: both positive and negative elements
   - NEUTRAL: factual statement, no emotional valence
2. Theme: PRICING | UX | PERFORMANCE | SUPPORT | FEATURE_REQUEST | OTHER
3. Summary: one sentence, max 20 words
4. Output: JSON array of {id, sentiment, theme, summary}
5. Process in order. Do not skip any comment.
6. Unintelligible/empty input:
   {"id": N, "sentiment": "NEUTRAL", "theme": "OTHER", "summary": "Not interpretable."}
7. Speed, slowness, freezing and crashing are PERFORMANCE, not UX.
8. Praise for one thing plus a defect in another is MIXED, and the theme is the defect's.
9. A factual statement about billing with no opinion is NEUTRAL, PRICING.
10. A wish for a feature whose absence holds the customer back is MIXED, FEATURE_REQUEST.
11. When a comment walks through several versions, the theme is that of the current complaint.
</rules>

<context>
{{comments}}
</context>
```

## What the rules settle

- Rules 7-11 each settle one close call between two themes or two sentiments.
- Rule 6 gives the exact object for empty or unreadable input.
- Replace the themes, and the close calls between them, with your own.

## Result on Haiku 5.5

Half the runs used `medium` effort and half `high`. Every label was right in 16 of 16 runs: 12 comments written before the rules and 12 written after them, 8 runs each. Sonnet 5.6 and Opus 5.6 also got every label right (`oaustegard/experiments` → `downskill-shots`). If a program parses the reply, add "Output the JSON array alone, with no code fence".
