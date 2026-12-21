# Comparative Analysis

**What Haiku 5.5 does**: It covers every option and applies the needs you state. Given four vendors
and three stated needs, it picked the only one that met them in 8 of 8 runs. When the trade-off is
left open it decides alone: it recommended the cheaper, faster-to-install vendor in 14 of 16 runs
and the other one in 2, without knowing which mattered more to the reader.

**What to write**: Which criterion outweighs which. With one line, 16 of 16 runs followed it.

```
24/7 support outweighs price, setup time and regions.
```

- Put hard limits first ("SOC 2 Type II now, at most $2,000 a month"), then the order of the rest.
- For a decision that repeats, write an ordered list of tests where the first match wins. See
  [step-by-step-analysis](../examples/step-by-step-analysis.md).
- Fix the last line ("Recommendation: <vendor>") if code has to read it.

It covers every dimension without being given a table or a list to fill in (24 of 24 runs). Ask for a table
when the reader wants a table.
