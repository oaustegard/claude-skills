# Haiku 5.5

## Editing a draft Haiku wrote

1. Cut the sentence near the top that lists what the post covers (entry 42):
   *This post covers what we built, what the numbers showed, why the cache made
   the tail worse, and what we did instead.* Five of six drafts had one, or
   *This is the story of…* in its place. The linter flags some of them.
2. Rename headers that point at the content without naming it (entry 7): *What
   we did instead*, *What we'd tell ourselves*, *The part we got wrong*. Every
   draft had at least two that open with What, Why or Where.
3. Remove bold from the leads of paragraphs and list items (entry
   29): *Measure the tail from the start.* Drafts had 5 to 13 each, and the
   linter did not flag them.
4. Check the end of the post for a reversal or a maxim (entries 2 and 12): *The
   lesson is not that caches are bad. It is that…*, *Measure p99 before you
   celebrate p50.*
5. Check each flagged list of three (entry 26). Many are real lists of three
   things, so most stay.

Em dashes did not appear in any draft, and participle tails were rare.

## Running the pass as Haiku

Not observed. Check your rewrite for the bolded leads in item 3, which the
linter will not catch, and run step 5.

Evidence: `oaustegard/experiments` `haiku55-skill-checks/` (six samples, one
prompt, `medium` effort).
