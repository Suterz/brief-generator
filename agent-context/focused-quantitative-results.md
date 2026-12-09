# Quantitative and experiment-result checks

`focused-quantitative-69f10c0` produced one usable result in four calls.
All four packets fit in the effective 18,432 slot with ample reserve;
none ran out of total completion space.

| Task / control | Result | Independent assessment |
| --- | --- | --- |
| Quantitative relationships, 02 flawed | Complete; 6,284 reasoning tokens | Found the omitted distance `y`, separated stress from stiffness/load capacity, and supplied a correction that preserves the separate empirical stiffness evidence. |
| Quantitative relationships, 02 valid | Capped at 8,000 | Descriptive final was appropriate; the trace returned to neutral-axis/cross-section caveats rather than ending. Do not score it. |
| Experimental outcomes, 05 valid | Capped at 8,000 | Descriptive final matched the number, study, outcome and one-animal scope. Do not score it. |
| Experimental outcomes, 05 flawed | Capped at 8,000 | Descriptive final found the plural attribution, but the trace was still rechecking equivalent forms of 444/495 and percentages. Do not score it. |

The two pairs used 1,193.52 and 1,396.13 model-call seconds,
respectively. Minimum context reserve was 2,867 and 3,723 tokens.
The measured failure does not justify raising context or completion
space. The capped traces had already reached the central judgment
and were still checking peripheral qualifications or equivalent
arithmetic when the runtime stopped them.

## One matched inference-setting intervention

The installed template saved with the experiment maps native effort
`low` to 50, `high` to 75, and `max` to 100, with `high` the default.
This directive is separate from the actual server reasoning cap.
Test effort 50 on **only** the 05 pair's same experimental-outcome
task, retaining native reasoning, identical whole packets and
instruction bytes, seed, 18,432 context, 8,000 reasoning and 9,800
total completion limits. The launcher must verify that the rendered
template really says 50. Capture failure or a false judgment is a
failed arm, not a signal to multiply variants.

**Prediction:** both calls finish before the cap while preserving the
specific one-animal distinction. That would show the previous nominal
effort setting can be unnecessarily expansive on a genuinely bounded
task; it would not qualify the rest of the reviewer. If either fails
again, stop this settings branch and report the exact remaining
problem. No replay of 01, 02 or 28, no increase in resource limits,
no reasoning-off fallback, no production integration.
