# Multi-Step Analytical Task

**Task type**: Recommendation from a decision rule
**Related gaps**: [comparative-analysis](../gaps/comparative-analysis.md), [multi-hop-reasoning](../gaps/multi-hop-reasoning.md)

## Original request

"Analyze this dataset summary and recommend whether we should expand into the European market."

## Prompt

```xml
<role>
You assess whether a company should expand into a new market.
</role>

<task>
Read the market data and give a recommendation in the format below.
</task>

<decision_rule>
Take the first line that applies.
1. The data gives no market size: DELAY.
2. The market is below $500M a year: DO NOT EXPAND.
3. A licence, approval or certification the company needs has not been granted yet: DELAY.
4. The payback period is given and is longer than 36 months: DELAY.
5. Otherwise: EXPAND.
</decision_rule>

<format>
## Market Size
[2 sentences with the figures from the data]
## Risks
[exactly 3 bullets, one sentence each, most costly first]
## Recommendation
[EXPAND, DELAY or DO NOT EXPAND, then one sentence naming the line of the decision rule in words]
## Confidence
[LOW, MEDIUM or HIGH, then one sentence naming what is missing from the data, or "nothing needed is missing"]
</format>

<rules>
1. Use only the data given. Write only figures that appear in it: no sums, remainders, conversions or
   projections.
2. Market size is the size of the whole market, not the company's expected revenue or share.
3. If the data names fewer than 3 risks, fill the remaining bullets with "No further risk stated."
4. Confidence is LOW when market size is missing, MEDIUM when payback, competitors or regulation is
   missing, and HIGH when all four are given.
5. At most 180 words.
</rules>

<data>
{{market_data_summary}}
</data>
```

## What the rules settle

- The decision rule is an ordered list where the first match wins, so a case that fits two lines has one answer. Phrases such as "manageable risks" leave the answer open.
- Rule 2 stops the company's own forecast from being read as the market size.
- Rule 4 ties confidence to which facts are present. It is not a report of how sure the model feels.
- The thresholds ($500M, 36 months) are conventions: replace them with yours.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 56 of 56 runs passed on 7 markets, including one with no market size, one that fits two lines of the rule, and one exactly on both thresholds. Sonnet 5.6: 14 of 14.
