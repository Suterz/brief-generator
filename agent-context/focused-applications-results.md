# Focused application ablation: both 01 variants passed this task

`focused-applications-27494af` kept the original whole-brief packets,
DeepSeek IQ2_XS stack, native reasoning, 18,432-token context,
8,000-token reasoning cap, and 9,800-token completion allowance.
It changed the broad explanation instruction to require examination
only of predictions in the worked example and transfer application.

| Case | Broad explanations | Applications only | Independent assessment |
| --- | ---: | ---: | --- |
| 01 valid | 8,000 reasoning; capped; 695.74 s | 4,194 reasoning; complete; 396.17 s | Correctly accepted the explicit upper-harmonic amplitude assumption. |
| 01 flawed | 8,000 reasoning; capped; 683.15 s | 3,108 reasoning; complete; 291.37 s | Identified the unspecified relative amplitudes and recommended a condition on strong enough upper harmonics. |

The narrowed task took 687.54 seconds for the pair, versus 1,378.89
seconds for the same pair's broad explanation calls. Its maximum
completion consumption was 44.2% and maximum reasoning consumption
52.4%. Reserved context headroom was at least 2,118 tokens.
A request to enlarge context or budgets is unsupported for this task.

This is **2/2 correct in a restricted task**, not a verified reviewer
for either complete brief. The facts and attribution tasks never
completed on the pair at the same budgets. No case was repaired or
released by this test.

## Next focused screen

Run `mechanisms` on the historical 02 pair and `declared_fact_bindings`
on the historical 28 pair. Preserve the full brief, original evidence,
and prior runtime settings. Do not pass expected target locations
to the reviewer or replay the successful 01 subset.

- **02 prediction:** a conclusion-first mechanism task completes
  without cycling through every fact. It finds the unsupported
  connection between bending stress and stiffness/load in flawed 02
  and preserves the corrected educational explanation.
- **28 prediction:** a declared-fact-only task completes, locates the
  absent continuation binding in flawed 28 and accepts it when
  authorized in the valid variant. This tests source attribution
  without asking one call to audit the entire prose and all bindings.

If these new trials complete but give wrong judgments, diagnose
semantic causes rather than raising token limits. If a specific task
still caps after its scope is narrowed, inspect where it spends its
trace before testing an inference-setting change or a further split.
No broad fixed reviewer is promoted by these screens. Both holdouts
stay closed.
