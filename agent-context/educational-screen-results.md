# First educational screen and bounded context correction

`31b0015` failed the five-case screen: accepted 01 and 08 passed,
flawed 01 falsely accepted, flawed 28 was a response-contract error,
and accepted 28 withheld. No citation repair started. The 54 timed
calls took 4,058 seconds and used 158,300 prompt and 32,473 completion
tokens. All calls produced schema-valid JSON; one output failed the
additional actionable-finding contract by naming a missing premise
without a correction.

The relevant strict same-bundle comparisons also failed:

| Profile, same 9 v2 cases | Matches | False accepts | False rejects | Withholds | Reviewer errors | Calls | Prompt / completion tokens | Call seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v8 | 3 | 0 | 2 | 0 | 4 | 49 | 227,203 / 69,301 | 7,819 |
| Scoped | 4 | 0 | 4 | 1 | 0 | 171 | 311,510 / 34,689 | 6,422 |
| Dual | 5 | 2 | 1 | 0 | 1 | 84 | 212,869 / 42,765 | 5,457 |

On all 18 strict focused cases v8 matched 4/18 and scoped matched 8/18.
The four generic development pairs scored 2/4 for v8 and 4/4 for
both updated scoped and dual. Updated scoped also matched the exact
01 pair and accepted 08 in its three-bundle probe, yet it has not
demonstrated reliability on the broader repaired cohort.

## Decisive receipt evidence

- **01:** Both educational calls inferred that having more harmonics
  makes the tone bright. Their own cited rule depends on harmonic
  balance. Neither tested varying the upper-partial amplitudes while
  preserving the example's fixed frequencies and overall loudness;
  the final decision faithfully propagated both errors. The same
  profile accepted the corrected 01, which actually fixes those
  amplitudes. This is failure to test applicability, not a JSON error.
- **Flawed 28:** The fact audit said that the true-size clause was in
  `d5-4-57`. Its challenge named `d5-4-58` in prose and still returned
  `clear`. `d5-4-58` had been shown in the shared authorized excerpt
  map because it supported another row, but was unauthorized for `f4`.
  Later, `steps/2[1]` gave an uncorrected missing-premise finding,
  converting the terminal verdict to a response-contract error.
- **Accepted 28:** The review correctly identified the necessary
  plan/elevation evidence but had only `d5-4-58` as authorized for
  `steps/2[1]`. Both frozen bundles explicitly declare `step-1`
  and `step-2` as prerequisites of `step-3`; those steps already
  cite facts supported by `d4-4-45` and `d5-4-57`. The separate
  `steps/2[2]` withhold mistook a limit on what the excerpts specify
  for a world claim requiring additional evidence.

## Follow-up prediction and limit

Keep the two calls and the frozen labels. Group only identical
authorization sets, and give prose the raw source excerpts of its
explicit, graph-checked prerequisites. Declared facts keep only their
own authorization. For worked results, use one short field in the
existing challenge to name a decisive fixed or free input and describe
what its variation would do. No additional semantic call is added.

Predict that flawed 01 rejects, its paired control and the fixed PCM
case still accept, and both 28 cases take the policy's expected paths,
including a verified citation-only repair. If that bounded replay
still misses material errors, do not promote the current local
configuration or continue cycling prompts. At that point, the next
informative comparison needs a stronger reference or a materially
different inference setup with the same evidence and evaluation.
No sealed packet is read on a screen failure.
