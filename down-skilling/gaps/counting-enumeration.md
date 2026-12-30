# Counting

**What Haiku 5.5 does**: It counts words and items well, and miscounts letters. It counted the fruits in a list of 120 words
(8 of 8), wrote lists of exactly 25 and 75 different items (16 of 16), and wrote texts of exactly 22,
35, 60 and 120 words (30 of 32 runs, the other two off by one word), when the prompt said what counts
as a word.

Asked how often the letter e appears in a sentence, it was right in 1 of 8 runs
and one or two short in the others.

**What to write**:

- Define the unit: "A word is any run of letters, digits, hyphens or apostrophes."
- Count letters and characters in code. Listing each word with its letter count first gave 4 of 4 at
  `medium` effort and 0 of 4 at `low`.
- Check any exact count in the calling code and retry with the number it got.

A range ("80-120 words") is a different problem: see [output-calibration](output-calibration.md).
