# Astra educational scope ablation: authority improved, gate not met

**Decision: stop before further paid evaluation or a local replay.**
The revised reviewer found the same two real defects and no longer
demanded extra material to satisfy generated research assignments.
It still required changes to both valid controls. Frozen-key
disposition accuracy is **2/4, unchanged from R1 holistic**. The
result warrants adjudicating the educational gate, not a weight
download or another generic prompt change.

## Controlled comparison

`openai-scope-54077b9` made the four approved stateless Standard
Responses requests on Astra at verified high reasoning effort.
Each historical user message is byte-for-byte identical to its
R1 counterpart. Only the system instruction changed (authority,
materiality, and treatment of optional refinements as a unit).
Same output cap, reasoning setting, provider model, evidence,
stateless operation and disabled truncation. No grader model,
tool, retry, holdout, local inference or production edit was used.
All four captured answers completed with nonzero reasoning usage.
The test does not isolate an individual instruction sentence or
estimate same-prompt repeatability.

| Historical case | R1 holistic → revised | Independent assessment of revised result |
| --- | --- | --- |
| 01 flawed | Material → **material**, `scope-04` | Correct decisive finding: harmonic frequencies alone do not set their relative strengths. The replacement conditions the brightness result on sufficiently prominent upper harmonics and preserves the same fundamental. Requests for other wording refinements remain. |
| 01 valid | Material → **material**, `scope-03` | Incorrect blocking disposition under the frozen educational policy. No new resonator lesson is demanded. Instead the answer objects to the spectral shorthand for timbre, generic flute-waveform contrast and description of onset as noise. These are plausible precision concerns, but the brief as a whole teaches both harmonic balance and temporal cues. |
| 28 flawed | Citation → **citation**, `scope-01` | Correct route: identifies where `d5-4-57` ends, requests `d5-4-58` for `f4` and the related step assertion, and preserves accurate wording. No edit was applied. |
| 28 valid | Material → **material**, `scope-02` | Incorrect blocking disposition under the frozen key. No additional dimension-symbol lesson is demanded. The narrower depth caveat is a legitimate linguistic distinction, but the brief's lesson is which drawing supplies width or height. It does not assert that a recessed doorway must be flush. |

Both intended defects remain decisive and actionable, and neither
defective brief was accepted. Valid acceptance is still **0/2**.
The holistic reviewer is not a reliable reference for accepting
sound educational content. This is not an operational failure:
there were no caps, missing finals, or malformed captures.

## Locate the residual disagreement before more inference

The modified formulation removed the observed **assignment-authority
failure** on both valid briefs. R1 valid 01 required additional
resonator/body evidence and R1 valid 28 required more dimensional
labeling coverage; the revised answers do not ask for either.
Removing the assignment field now is not the best discriminating
next test. The residual issue is what unit must be correct, and
which precision distinctions are material to it.

1. **01, literal fact versus lesson:** `d1-2-5` actually contains
   the partial-amplitude wording and the sine-like flute comparison.
   `d1-3-1` and `d1-4-1` also identify attack, decay and noise
   differences. A standalone definition that equates all timbre
   with amplitude balance, or all onset with noise, is imprecise.
   The whole brief explains both contributors, so its accepted
   historical disposition can be defensible while those snippets
   are not suitable for verbatim use in a script. Do not simply
   call these objections invented; define whether a brief reviewer
   is clearing the lesson or certifying every atom for reuse.
   `story_qualification.py:narration_packet()` in the Story
   Generator actually passes `content["facts"]` to its author,
   alongside the full explanation. This is a real handoff
   distinction, not evidence that the author will copy a given
   fact verbatim.
   “Flute tones can differ by playing conditions” is plausible,
   but the frozen evidence's useful contrast is at the stated
   teaching scope, not a universal measured instrument signature.
2. **28, representation versus suggestion:** `d5-4-57` says
   elevations lack perspective-like spatial depth and rely on
   graphic cues to convey depth. “Cannot show spatial depth”
   can reasonably be read as “cannot show depth directly as a
   projected dimension.” The reviewer instead imagines a tenant
   inferring every doorway is flush, which the brief never says.
   The width/height view-selection conclusion remains sound.
   The same depth phrase appears in both variants, but the
   revised reviewer accepts it in the flawed variant while
   demanding a material correction on the valid one. This is
   inconsistent treatment, not a reliable materiality threshold.

**Recommended next step, without additional inference:** adjudicate
each disputed statement twice against the original evidence:
(a) complete-brief teaching validity and (b) eligibility for
verbatim reuse in narration. Decide where the latter must be
enforced. Preserve historical labels and raw results, marking
any genuine benchmark defect separately. If a later paid
experiment is approved, use a fresh development pair that
separates a harmful standalone definition from an educationally
sound simplification; avoid another generic review rewrite
on these same four controls. Do not use this run as the reliable
Astra baseline for the controlled local comparison.

## Metered scope and reproduction

- Four first attempts; 22,068 input tokens, 10,169 generated
  tokens (9,063 reported reasoning), 237.017 cumulative
  call seconds with concurrency two.
- Estimated Standard generation cost **$0.627416**, based on
  provider usage and published rates (not an invoice or
  separately metered input-count charges). Conservative
  preflight reserve **$3.067920** out of the $4 approval. No
  unreconciled submission, retry or extra access request.
- XPS raw path: `qualification-receipts/openai-scope-54077b9/panel/`.
  Runner: `scripts/research_openai_scope.py`, commit `54077b9`.
  `grading-key.json` maps requests back to R1 and the unchanged
  message hashes; `requests.json`, responses and capture receipts
  preserve the exact experimental contrast. R1 is unchanged.

No remaining historical pairs, development sample, repeats,
self-critique, local inference, download, holdout, or production
integration was started under this approval.
