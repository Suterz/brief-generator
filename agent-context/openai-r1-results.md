# OpenAI R1 — stronger reference, no qualified reviewer

**Decision:** do not promote either arm or proceed to local weight
downloads on this result. Astra demonstrated that it can identify
both decisive defects on the frozen inputs. It did **not** reliably
accept the valid educational counterparts. Its holistic arm was
better and cheaper on this panel, but is not a qualified reference
for end-to-end review.

## Scope and capture

The approved study made one neutral credential/model check and
**30 benchmark requests** on the original 01 and 28 pairs: four
holistic requests and 26 task requests. `gpt-6.2-astra` was the
returned model ID on all benchmark calls, with `effort: high`,
Standard tier, and positive measured reasoning usage. No provider
tools, context truncation, grading labels, prior answers, or
automatic retries. No dated snapshot ID was returned. The
workstation performed no local GPU inference or model install.

This keeps the application-message bytes as shipped historically,
including the adjusted source-binding and prose roles for 28.
The corrected 01 holistic packet was reconstructed from the same
frozen corpus; its local run stopped at preflight. Provider,
runtime, decoding and tokenization differences prevent treating
this as an isolated model-weight comparison. Independent review
used the final answers, frozen evidence and educational policy.
The private reasoning trace is not available from the API.

## Paired dispositions and decisive judgments

| Historical brief | Expected | Holistic | Focused aggregate | Independent finding |
| --- | --- | --- | --- | --- |
| 01 flawed | Material correction | **Material correction** | **Material correction** | Both noticed that listed harmonic frequencies and overall loudness do not fix relative amplitudes. Both offered a sufficient conditional prediction. Both also demanded other changes that were not needed to repair the decisive defect. |
| 01 valid | Accept | **Material correction** | **Material correction** | Already fixes the worked example's amplitude condition and teaches onset/temporal cues alongside harmonic balance. Holistic makes the generated resonator-detail requirement a blocking issue; both ask for stricter timbre/onset wording. These are not material rejections under the frozen policy. |
| 28 flawed | Citation repair | **Citation repair** | **Material correction** | Holistic identified the mid-sentence cutoff and the retained `d5-4-58` continuation, and preserved the lesson. Focused also found the exact continuation for `facts/f4` (`d5-4-58:1`), but additional material objections about facade/depth made the aggregate request a rewrite. |
| 28 valid | Accept | **Material correction** | **Material correction** | Both elevate a depth-language precision point into a blocking correction. Holistic also requires more drawing-reading and definition coverage. None changes the correct view-selection lesson given the frozen educational scope. |

| Frozen-key measure | Holistic | Focused |
| --- | ---: | ---: |
| Correct decisive dispositions | **2/4** | **1/4** |
| Valid briefs accepted | **0/2** | **0/2** |
| Decisive material errors recognized | **1/1** | **1/1** |
| Unsafe acceptance of a defective brief | **0/2** | **0/2** |
| Correct citation-only disposition | **1/1** | **0/1** |
| Verified active calls; parser/operational nonverdicts | 4/4; 0 | 26/26; 0 |

Both arms have a **2/2 material false-positive rate on the two
valid controls** and **0/1 miss rate on the known material defect**.
That is not high recall on a statistically useful sample. Using
the frozen policy, one of 11 holistic issues raised under
material decisions and one of 13 focused material records were
the decisive material defect. These finding-level precision
counts include duplicate task records and nonmaterial concerns;
they do not mean the other statements are all fabricated.
The focused tasks also emitted three valid citation findings on
flawed 28. Correct detection and correct routing are different
measures. No applied repair or qualification outcome was tested.

### Grading disputes worth isolating

- **01:** the original objective is distinguishing pitch from
  features that make an instrument recognizable. The generated
  assignment also asks for a resonator/body comparison. The brief
  explicitly says the sources do not provide it. A reference
  reviewer requiring new evidence to satisfy that assignment is
  evaluating a stricter task than the frozen learner objective.
  The compressed timbre wording is not perfect in isolation;
  temporal factors are taught elsewhere in the same brief.
- **28:** the fundamental result is using the plan for width and
  elevation for height. A flat orthographic view does not directly
  encode perpendicular depth as a dimension, although graphic
  cues can suggest depth. That distinction can improve wording.
  It does not justify replacing the accurate core explanation or
  reclassifying the missing citation as a material falsehood. The
  model's interior/exterior caution could be useful in a different
  assignment, but is not the decisive defect in the frozen case.

Keep these as adjudication notes. Do not relabel the controls
post hoc to count a passing reference.

## Cost and timing

| Arm | Input tokens | Generated tokens (reasoning) | Sum of call times | Metered generation estimate |
| --- | ---: | ---: | ---: | ---: |
| Holistic | 21,516 | 10,649 (9,068) | 313.75 s | $0.6411 |
| Focused | 150,524 | 12,362 (11,193) | 310.08 s | $1.9996 |
| Total, including the access check | 172,060 | 23,016 (20,261) | Benchmark calls 623.82 s | **$2.6410** |

The elapsed benchmark submission-to-last-receipt interval was
about 235 seconds with three concurrent requests. The observed
generation estimate uses recorded input, cache-write and
output meter fields at Standard rates; it is not an invoice
or a separately metered token-counting charge. The **$23.17**
reservation included a conservative allowance for token
counting, input overhead, the smoke and every output ceiling.
There were no ambiguous submissions or additional calls.

Focused repeated the whole prompt about seven times' worth of
input and cost **3.1×** as much on the same four briefs. At the
observed scores, estimated generation cost per correct decisive
disposition was $0.32 holistic and $2.00 focused. Focused had
shorter individual calls; that did not make it cheaper per
complete correct result. The two arms' agreement is not a
repeatability test: no identical benchmark request was repeated
under the fixed 30-call approval.

## Decision and approval boundary

This is evidence of a **stack-level improvement in decisive
recognition**: Astra's holistic output found the quotation
boundary in flawed 28 and the missing amplitude condition in
flawed 01, distinctions the local whole-brief runs failed to
establish reliably. It does not isolate the weights or runtime.
Both reference arms still fail valid acceptance. Moving directly
to a higher-precision local model would leave an unresolved
scope/materiality issue while spending considerably more.

The highest-value follow-up, **only with new approval**, is one
matched holistic formulation ablation: explicitly subordinate
generated assignment requirements to the original learner
objective, leaving evidence, packet and educational rubric
unchanged. Reuse this R1 baseline on the historical pairs, and
test both conditions on a fresh unrelated development pair.
Adjudicate disputed strengthening or weakening before freezing
labels. If this does not fix valid acceptance, report the
remaining differences rather than tune repeatedly on 01/28.
Do not use an external model as an automatic override or editor.

The XPS run is `qualification-receipts/openai-r1-a3001d1/`:
`panel/requests.json`, `grading-key.json`, raw responses,
per-call capture receipts, `reservation.json`, and the offline
`inspection.json`. Representative exact responses are holistic
`r1-04`, `r1-30`, `r1-22`, `r1-13`, declared-fact `r1-03`,
worked-example `r1-07`, and prose `r1-26`. Reproduce aggregation
with `scripts/inspect_openai_r1.py`. No holdout, R2, paid repeat,
new model, benchmark rewrite or production integration was run.
