# Text Classification with Two Labels

**Task type**: Classification with decision rubric
**Related gaps**: [nuanced-classification](../gaps/nuanced-classification.md)

## Original request

"Categorize these support tickets by urgency and topic."

## Prompt

```xml
<role>
You classify support tickets.
</role>

<task>
Give each ticket one urgency and one topic.
</task>

<rules>
1. Urgency:
   - CRITICAL: a whole team or site cannot work; data lost; a security breach; or one person locked
     out with a deadline today.
   - HIGH: a feature that fails, always or some of the time; one person locked out; a wrong charge.
   - MEDIUM: slow or awkward, but the work gets done.
   - LOW: a question, a request, praise, or something that only looks wrong.
2. Topic, the first that fits:
   - BILLING: charges, invoices, seats, plans.
   - AUTHENTICATION: signing in, passwords, permissions.
   - INTEGRATION: a connection to a named product from another company.
   - PERFORMANCE: something is slow, freezes or does not load.
   - DATA: importing, exporting, or records that are missing or wrong.
   - UI: how a screen looks, how it is laid out, or how many steps it takes.
   - OTHER: none of these.
3. The customer's tone and capital letters don't change the urgency. What happened does.
4. A ticket with two problems takes the urgency and topic of the more urgent one.
5. "reason": at most 15 words.
6. Output a JSON array alone, with no code fence: [{"id": int, "urgency": str, "topic": str, "reason": str}]
</rules>

<tickets>
{{tickets}}
</tickets>
```

## What the rules settle

- Urgency is defined by what happened: who is blocked, and whether the work still gets done.
- Topics are listed in priority order, so a ticket that fits two has one answer.
- Rule 3 covers shouting about a small thing and calm reports of a serious one.
- A deadline today turns one locked-out person from HIGH into CRITICAL. That is a convention: replace it if yours differs.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. Every label was right in 16 of 16 runs, on 26 tickets in two batches. Sonnet 5.6: 4 of 4.
