# Three-task whole-brief screen: cap saturation

`focused-three-task-b886e87` verified all six frozen inputs for each
of the three tasks. All 18 requests fit the effective 18,432-token
slot and produced final text, but every reasoning trace reached the
8,000-token cap. **Zero of six briefs had a complete set of scorable
captures.** This is an operational result, not semantic accuracy
of 0/6.

| Task | Calls | Reasoning cap hits | Minimum context reserve | Max completion usage | Call seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Facts and observations | 6 | 6 | 2,144 tokens | 83.9% | 4,090.435 |
| Explanations and applications | 6 | 6 | 2,133 tokens | 87.2% | 4,131.547 |
| Evidence attribution | 6 | 6 | 2,087 tokens | 87.8% | 4,179.832 |

Total: 92,145 prompt tokens; 149,395 generated tokens, of which
144,000 were reasoning; 12,401.814 seconds (~3h27m). Peak sampled
GPU use was 13,786 MiB and peak host `MemTotal - MemAvailable`
was 53.21 GiB. The host swap and major-fault counters advanced
during the run; these are machine-wide signals, not per-process
attribution. The near-limit completion counts came from
reasoning consumption, not observed clipping of the visible final.
No input failed preflight. Raising context does not address this
particular failure.

The capped final answers are diagnostic, not scorable:

- Facts correctly identified the plural attribution in flawed 05
  and gave a singular replacement.
- Attribution identified the precise missing `d5-4-58` continuation
  in flawed 28 and correctly proposed amending `facts/f4`'s binding,
  but also raised secondary wording objections.
- Explanations missed the decisive free amplitude in flawed 01.
  Its reasoning revisited definitions, cited facts and general scope;
  the final defended the pitch/timbre mechanism and checked harmonic
  frequency arithmetic instead of testing the brightness prediction.

The last failure motivates one controlled decomposition test.
`worked_examples` is part of a possible split of the existing
explanations task into applications and mechanisms. Run only this
replacement task on the original 01 pair first. Give it the complete
brief, but explicitly start at the example and transfer results.
Keep model, settings, 18,432 context, 8,000 reasoning cap, 9,800
completion, and exact case packets fixed. **Prediction:** it completes
both sides and names unfixed amplitude in the defective version
without rejecting the explicit amplitude condition in the positive.

This targeted task is not yet a four-task reviewer. If it works,
test the complementary mechanisms task and decide what to do about
the still-capped facts and attribution tasks. If it still caps while
doing unrelated work, a further budget increase would not by itself
demonstrate that the task is bounded. Inspect the trace and choose at
most one matched correction to the identified cause. No replay of
the other 16 requests, context escalation, or holdout access follows
from this result.
