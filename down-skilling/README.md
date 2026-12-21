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
test set, and adds a worked example only where a rule still misses. These
choices were tested on Haiku 5.5, Sonnet 5.6 and Opus 5.6 on 2026-12-21
([`downskill-shots`](https://github.com/oaustegard/experiments/blob/main/downskill-shots/RESULTS.md)).
Haiku 4.5 needs many worked examples; its method is in
[references/haiku-4-5.md](./references/haiku-4-5.md).

[SKILL.md](./SKILL.md) holds the full prompt architecture and the self-check
checklist. `gaps/` lists tasks where Haiku falls short of Opus and what to do about
each, mostly from Haiku 4.5, and `examples/` has worked before/after prompts. Version history is in
[CHANGELOG.md](./CHANGELOG.md).
