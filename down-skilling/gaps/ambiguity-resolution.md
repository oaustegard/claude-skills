# Ambiguity Resolution

**What Haiku 5.5 does**: It picks one reading and does not say that there was another. Asked which
product did best in a table of units, revenue and margin, it named the revenue leader in 6 of 8 runs
and the profit leader in 2. Asked to remove duplicates from a contact list, it kept the first copy of
each row in 7 of 8 runs and removed nothing in the other. "Next Friday" was read as intended in 8 of 8.

**What to write**: The reading you want, as a definition. With one line each, 24 of 24 runs took the
intended reading.

```
Best means the highest gross profit (revenue times margin).
Two rows are duplicates when their email addresses match, ignoring case. Keep the last row of each set.
```

Words that usually need one: best, top, recent, active, duplicate, large, soon, some.

Two related techniques were not measured. When the reading depends on the input, name the signal: "If the message mentions an invoice number,
'account' means the billing account. Otherwise it means the login."

If a wrong guess is expensive, ask for the reading as an output field (`"best_by": "gross_profit"`),
so that the calling code can see it.
