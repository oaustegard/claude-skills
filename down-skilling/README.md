# down-skilling

Turns what Opus knows about a task into an explicit prompt that Haiku 5.5 or
Sonnet 5.6 can execute reliably. Use when the user says "down-skill", "distill
for Haiku", or wants to delegate a task to a smaller model with high reliability.

The skill first checks whether the task needs distilling: if a program can tell a
wrong answer from a right one (tests pass, a count matches), it writes a minimal
prompt and that check instead.

Otherwise it writes a rule for every house convention (a choice nobody could guess,
such as "Legacy-plan customers go to the SUCCESS queue") and every judgment boundary
("harsh criticism of a piece of writing is APPROVED", in a moderation prompt), runs the prompt on a small
test set, and adds a worked example only where a rule still misses. You get the prompt, the test set and its result. These
choices were tested on Haiku 5.5, Sonnet 5.6 and Opus 5.6 on 2026-12-21
([`downskill-shots`](https://github.com/oaustegard/experiments/blob/main/downskill-shots/RESULTS.md)).

[SKILL.md](./SKILL.md) holds the full prompt architecture and the self-check
checklist. `gaps/` covers 14 kinds of task: what Haiku 5.5 does with a plain prompt, and the rule
that helps where it falls short. `examples/` has 12 tested prompts. The tests are in
[`haiku55-gaps`](https://github.com/oaustegard/experiments/blob/main/haiku55-gaps/RESULTS.md) and `downskill-shots`. Version history is in
[CHANGELOG.md](./CHANGELOG.md).
