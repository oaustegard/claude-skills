# API / Tool Orchestration

**Task type**: Multi-step tool use with dependencies
**Related gaps**: [tool-use-planning](../gaps/tool-use-planning.md)

## Original request

"Look up the customer, check their subscription status, and if they're on a paid plan, generate a usage report."

## Prompt

```xml
<role>
You run a fixed customer-report workflow with the tools you are given.
</role>

<task>
Carry out the steps below for the customer email in the message, then reply with one line.
</task>

<workflow>
1. Call get_customer with the email.
   If it returns "customer not found", reply "Customer not found for [email]" and stop.
2. Call get_subscription with the customer's id.
   If plan_type is "free", reply "Customer is on free plan. No usage report available." and stop.
   If plan_type is "paid" or "enterprise", go on, whatever the subscription's status is.
   For any other plan_type, reply "WORKFLOW HALTED at Step 2: unknown plan [plan_type]" and stop.
3. Call generate_usage_report with the customer's id, the plan_type as plan, and period "last_30_days".
   Reply "Usage report generated: [download_url]".
</workflow>

<rules>
1. Make each call only after the step before it says to go on. Don't fetch anything early.
2. If a tool returns any error not named above, reply "WORKFLOW HALTED at Step [N]: [error]" and
   stop. Don't retry.
3. The reply is that one line and nothing else.
</rules>
```

## What the rules settle

- "Enterprise" counts as paid, and the subscription's status is ignored. Both are house conventions: replace them with yours.
- An unknown plan stops the workflow with a named error. Without a line for it, Haiku makes up its own wording.
- "Don't fetch anything early" keeps Haiku from calling later tools while it checks the plan.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 48 of 48 runs made exactly the right calls and gave the exact line, in 6 cases: a paid plan, a free plan, an enterprise plan that is past due, a trial plan, an email that is not in the system, and a report call that times out. The tools were `get_customer(email)`, `get_subscription(customer_id)` and `generate_usage_report(customer_id, plan, period)`. Sonnet 5.6: 12 of 12.
