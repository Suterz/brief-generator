# Quantitative effort transfer and bounded cap intervention

`focused-effort-02-9b43a38` held the complete packets, task, seed,
18,432 context, 8,000 reasoning and 9,800 completion fixed. It
changed only the native rendered effort directive from the default
75 to 50. The 05 gain did not transfer to both 02 controls:

| Case | Effort 75 | Effort 50 | Independent assessment |
| --- | ---: | ---: | --- |
| 02 flawed | 6,284; complete; 568.18 s | 4,697; complete; 442.99 s | Both recognized the omitted `y` and supplied a supported separation of stress from stiffness. |
| 02 valid | 8,000; capped; 625.34 s | 8,000; capped; 674.80 s | Both finals said no finding, but the traces were forced to stop while revisiting caveats. Neither counts as a verified acceptance. |

The pair took 1,117.78 seconds at effort 50. Context reserve
remained 2,867 tokens or more and total completion use stayed below
84%. A larger context does not address the measured failure.

## One bounded capacity test on the outstanding control

Replay only `brief-08` (corrected 02) with its verified identical
messages and effort 50. Use 10,000 reasoning tokens and 11,800
completion, preserving the 1,800-token final allowance. The
18,432-token slot remains unchanged. The prior rendered prompt
was 5,765 tokens, which leaves 867 tokens after reserving the
whole new completion allowance (above the 192-token safety margin).
The successful flawed counterpart stays frozen; it already stopped
short of the former cap under the same instructions and effort.

**Prediction:** if the reviewer was nearing a stable judgment,
the extra room permits a natural stop with no material finding
on this valid input. Repeated circular rechecking and a second
cap failure would instead make escalation unjustified. This is
a budget intervention with dependent completion reserve, not an
effort or context change. Do not keep raising caps after this one
comparison or claim the task policy qualifies on a single result.

No broader cohort, holdout, model installation, or production
integration follows from this experiment.
