# Multi-Hop Reasoning

**Opus**: Chains 5+ reasoning steps naturally. Maintains coherence
across long inference chains.

**Haiku**: It depends on the kind of hop.

- **Explicit chains**, where each hop is a stated lookup or state update, are
  reliable. Haiku 4.5 scored 100% on 30-hop function iteration, 25-operation
  state tracking and 16-leaf nested arithmetic at low effort (2026-07-15).
- **Latent chains**, where the model must construct the hops itself
  (cause→effect→consequence, unstated intermediate conclusions), have not been
  measured. As a cautious guess, don't count on more than 3 hops.

**Mitigation** (for latent chains): Decompose into sequential sub-tasks with
explicit outputs, which turns a latent chain into an explicit one.

```
Step 1: Extract [A] from the input.
Step 2: Using [A], determine [B] by [specific method].
Step 3: Given [B], select [C] from [enumerated options].
```

Ask for each step's result as a field in the output. Don't ask for the
reasoning itself: Haiku 5.5 rarely follows instructions about its own thinking,
and on Sonnet 5.6 a request to write out reasoning can be refused
(`reasoning_extraction`).

Never rely on Haiku to chain more than 3 *latent* inferences silently.
If the task requires 4+ such hops, split into separate prompts or make
intermediate results explicit in the process steps. Explicit chains need no
such split.
