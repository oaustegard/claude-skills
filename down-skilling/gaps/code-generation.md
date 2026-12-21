# Code Generation

**What Haiku 5.5 does**: The main path works. In 24 of 24 runs on three small Python functions, the
code gave the right result on ordinary input. The behaviour that you did not specify is where it
differs from what you want: missing values, empty input, invalid input, ranges that touch. Runs also
differed from each other, for example on whether an average with no valid price
is `None` or `0.0`.

**What to write**: One line per case you care about. That took the checks passed from 52 of 96 to 93
of 96.

```
Write a Python function avg_price(rows) that returns the average of the "price" values in a list of dicts.

Prices may be numbers or numeric strings. Skip a row whose price is missing, None or not numeric.
Return None when no price is left.
```

- Name the cases: empty input, missing keys, wrong types, values on the boundary, bad arguments.
- Say what each one does: skip, default, or which exception.
- For code that has to match a codebase, paste 10-20 lines of it and name what to copy (naming,
  error handling, import style). This was not measured.

**Effort**: use `medium` or higher. All three remaining misses came at `low`, in a function that merges
overlapping ranges: the code ignored a rule that ranges which only touch, such as (1, 3) and (4, 6), merge
too.

Run the code against tests, and send a failure back with its message.
