# Implicit Constraints

**What Haiku 5.5 does**: It writes something sound that ignores the constraint you took for granted.
Without a rule, 8 of 8 SMS reminders were longer than one 160-character message, 8 of 8 alt texts ran
over 200 characters and came with a heading, and 8 of 8 commit messages arrived in a code fence. In a
customer email about an outage, written from internal notes, 5 of 8 told customers that staff had skipped
a test, and one
said that pending charges had been reversed, which the notes did not say.

**What to write**: The constraint, with its number or its list. That took the runs passing every check
from 3 of 32 to 31 of 32.

```
At most 160 characters. Output the message only.
Leave out staff names, server names and which internal step was missed.
The subject line has at most 60 characters and no final period. Output the message only, with no code fence.
```

Go through these for every prompt:

- Where the text is shown or parsed, and the limit there
- Who reads it, and what they must not see
- What surrounds it: heading, greeting, code fence, sign-off, or nothing
- What the source leaves unsaid that the reader will ask about, and what to do about it
