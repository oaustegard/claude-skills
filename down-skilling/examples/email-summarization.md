# Email Thread Summarization

**Task type**: Information extraction with structured output
**Related gaps**: [ambiguity-resolution](../gaps/ambiguity-resolution.md), [implicit-constraints](../gaps/implicit-constraints.md)

## Original request

"Summarize this email thread for someone who just joined the project. Focus on what matters: decisions made, action items, open questions."

## Prompt

```xml
<role>
You summarise email threads for someone who has just joined the project.
</role>

<task>
Pull the decisions, the open action items and the open questions out of the thread.
</task>

<rules>
1. Output exactly these three sections, in this order:
   ## Decisions
   ## Action Items
   ## Open Questions
2. Every entry is one line starting with "- ". A section with no entries holds only the word "None."
   with no dash in front.
3. A decision is something the thread settled. Give the final version only: leave out options that
   were dropped and positions that later changed.
4. A proposal nobody accepted is not a decision. Assigning a task is not a decision either.
5. An action item reads "- [Person]: [task] ([deadline])". When the thread gives no deadline, write
   "(no deadline)".
6. When the person doing the task names a different deadline from the one asked for, use theirs.
7. Leave out tasks the thread shows as already done.
8. An open question is one that nobody in the thread answered. Phrase it as a question.
9. Leave out greetings, thanks, small talk and signatures. Use names as they appear in the thread.
10. At most 150 words. Output the three sections alone.
</rules>

<thread>
{{email_thread}}
</thread>
```

## What the rules settle

- Rules 3 and 4 say what counts as a decision: the final version, and only when someone accepted it.
- Rule 6 settles a deadline that two people state differently.
- Rule 7 leaves out finished tasks. Without it, Haiku lists finished tasks as open.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 31 of 32 runs passed on 4 threads: a decision that is reversed, small talk with one question, an incident fixed in the thread, and a budget that is haggled down. The miss added the dropped figure to a decision ("down from the proposed 20k"). Sonnet 5.6: 8 of 8.
