# Tool Calls in Order

**What Haiku 5.5 does**: It works out the order by itself. On a five-call task (find the customer, check
the plan, get usage, get the exchange rate, send) it never sent a report it should not have, never
repeated a call and never broke a dependency. It does fetch ahead: for a customer on the
free plan, where it should stop after the second call, it also fetched usage and the exchange rate in 4
of 8 runs. Counting those, 28 of 32 runs made exactly the right calls.

**What to write**: The steps, with the point where each path ends. That gave 32 of 32.

```
Steps: find_customer; get_subscription, and stop here if the plan is free ("paid" and "enterprise" both
count as paid); get_usage for 2025-03; get_exchange_rate from USD to EUR; send_report with the total in
euros. If a call returns an error, stop and say which one.
```

- This matters when a call costs money, is slow, or reads data the task has no business reading.
- Define the words that decide a branch, such as which plans are "paid".
- "Before calling any tool, list what you need" does not do the same job: 24 of 32 runs made exactly the
  right calls with it.

In long agent prompts at `low` effort Haiku can stop early or skip a check. Anthropic's
[guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5#prevent-early-stopping-in-long-agent-prompts)
has tested wording for that. It was not measured here.

Example: [api-orchestration](../examples/api-orchestration.md).
