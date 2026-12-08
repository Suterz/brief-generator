# Brief reviewer qualification: gate and stage audit

## Equivalent verdicts and qualification

| Frozen benchmark v1, raw labels | Original `d20070d` | Scoped `94b2416` |
| --- | ---: | ---: |
| Matching verdicts | 24/35 | 21/35 |
| Positive controls accepted | 23/30 | 20/30 |
| Flawed controls rejected | 1/5 | 1/5 |
| False acceptances | 4 | 3 |
| Positive-label rejections | 7 | 6 |
| Withholds | 0 | 1 |
| Reviewer errors | 0 | 4 |

This is a verdict comparison, not a controlled performance experiment: the
original replay used 8,192 context for 20 cases and 12,288 for the other 15.
On the 33 unchanged bundles, the original matched 22/33 and scoped matched
21/33. Auditing the original v1 labels in place would yield 22/35 for the
original reviewer and 23/35 for scoped, treating the originals of 15 and 19
as defective. Those numbers do not measure the repaired v2 artifacts.

The full scoped gate failed: only flawed 02 both rejected and named its
audited defect with a valid terminal receipt. The core repeat returned 7/10
expected verdicts and agreed with the first run on 9/10; flawed 28 changed
from a contract error to a rejection. `94b2416` produced 512 timed call
receipts, totaling 19,181 model-call seconds. The earlier incomplete
8,192-context baseline attempt is separate from this full-gate distribution.

## All 14 v1 mismatches

| Case | Classification | First failure and downstream effect |
| --- | --- | --- |
| 01 flawed | False acceptance | Prose audit called `example/result[1]` supported. The proposal exposed free harmonic amplitude and admission agreed. Effect said in prose that the source was obeyed and the prediction failed, but emitted `rule=violates`. That branch discarded the candidate before scope and outcome, propagating the audit error. |
| 05 flawed | False acceptance | Prose audit approved the plural attribution at `steps/2[0]` and `conclusion[2]` although `d1-2-12` reports one test animal. The later direct check addressed the statement about vision at `conclusion[3]`; it did not revisit the numerical subject. |
| 06 accepted | False rejection | At `introduction[1]`, the audit treated the brief's own analytical contrast as a claim about what the experimenters explicitly said. Direct inference repeated that attribution and preserved the rejection. |
| 08 accepted | False rejection | Prose packet construction omitted the independently recomputed `calc-2` and `calc-3` from the allowed IDs despite cited operand `d1-4-1`. The audit recognized the correct arithmetic but marked both as citation gaps. The gaps bypassed direct inference; no later stage corrected the missing binding. |
| 09 accepted | Response-contract failure | Source-law transcription for `steps/2[0]` remained non-arithmetic; the formalizer aborted instead of leaving the prose support question open. |
| 10 accepted | Response-contract failure | Source-law transcription for `steps/0[1]` remained non-arithmetic. The same abort converted inability to formalize into a reviewer error. |
| 11 accepted | Uncertainty / withhold | The audit correctly described Hamilton's rule at `introduction[0]` but routed the qualitative summary into mathematical dependency analysis. Inability to formalize withheld a claim the audit had explained; the worked checks did not settle this row. |
| 12 accepted | Response-contract failure | Fact audit returned `source_limit` for `facts/f6`. The orchestrator treated this source limitation as a non-claim and terminated before prose review. |
| 15 accepted | Confirmed benchmark defect | Prose audit correctly flagged `steps/1[1]`: `f2` cited `d2-1-13`, while the exact conferee-composition clause is in uncited `d2-1-1`. The audit's suggested gap ID was imprecise; rejection was still justified. |
| 16 flawed | False acceptance | Audit of `conclusion[0]` treated evidence for the keyblock and color-block operations as evidence for their stated order. No later check addressed the order. |
| 19 accepted | Confirmed benchmark defect | Prose audit correctly identified the missing authorized king-safety rule and legal-move definition at `conclusion[3]`. `d3-1-6` did contain Art. 3.9.2 but was uncited; parts of the audit incorrectly described it as absent. Direct inference did not correct the source lookup, and the independent lack of retained Art. 3.10.1 still justified rejection. |
| 23 accepted | Positive-label rejection; semantic adjudication open | Audit and direct inference both flagged `conclusion[2]`. Sources support the mechanism and lower effective limit. Whether they also establish the claim's dependence of available liquid water and melting rate over colder conditions is less clear; the receipts do not justify treating the whole sentence as a confirmed false rejection or editing the control. |
| 26 accepted | False rejection | At `conclusion[3]`, the audit demanded source proof of an explicitly stated hypothetical premise about unscaled branch lengths. Direct inference repeated that demand; the separate worked-case check did not correct it. |
| 28 flawed | Response-contract failure | Fact audit correctly identified `facts/f4` and uncited `d5-4-58`. Later prose returned `supported` plus a nonempty `gap_ids` at `steps/1[1]`. The terminal contract error took precedence over the earlier correct finding; the independent repeat rejected. |

There were no identified infrastructure failures in the 35 terminal
receipts. Among the 14 nominal mismatches, nine ended in an opposing
verdict (including two confirmed benchmark defects), one withheld, and
four were contract/orchestration errors. The latter are not all malformed
JSON: three involved representing or classifying claims in the expected
form, and one was a contradictory structured answer.

## Topic 01: receipt-level stage grading

This is the selected `example/result[1]` witness across three preserved
runs, not an unbiased estimate over all claims. “Correct” means the
stage both expressed its assigned decision and kept the physically
plausible free-amplitude candidate in play. No unexecuted stage is scored.

| Stage | `94b2416` full | `2c35904` focused | `749316d` focused | Correct / reached |
| --- | --- | --- | --- | ---: |
| Proposal | Weak nonzero harmonics | Weak nonzero harmonics | Weak nonzero harmonics | 3/3 |
| Admission | Admitted | Admitted | Uncertain despite identifying the free input | 2/3 |
| Source effect | `violates`, contradicting its explanation | Obeys | Obeys | 2/3 |
| Case scope | Unreached | Outside: treated amplitude as fixed | Within: amplitude is free | 1/2 |
| Outcome comparison | Unreached | Unreached | Conflicts | 1/1 |
| Accepted as a validated challenge | No | No | No: admission uncertainty blocked it | 0/3 |

The frequency-only proposal for `example/result[0]` in the full gate
instead violated the stipulated harmonic frequencies and was correctly
excluded. In the latest focused arm, the opposite error occurred on
08: an unanchored scope judgment about the stated sample rate was
converted into a rejection of a valid calculation. A numerical match
alone would also be insufficient if inputs, units, or attribution were
wrong. Neither mechanism can be used as an automatic verdict.

## Implemented changes and measured state

- Benchmark v2 retains the v1 manifest and changes only the paths of the
  two independently verified defects. Full hashes and exact evidence are
  recorded in `benchmarks/README.md` and each `BenchmarkRepair/1` receipt.
- `dc5922d` separates a confirmed counterexample, rejected witness,
  inconclusive search, inability to formalize, and independent support.
  Python checks equation syntax, source boundaries, exact quotation
  presence and outline dependencies. DeepSeek verifies whether the
  quotations establish the restrictions in their declared roles before
  the numerical search. Unestablished assumptions do not constrain it.
- The older full gate made all verified facts eligible in every prose
  section. The scoped packet now uses section-bound `fact_ids` and
  `origin_ids`; uncited verified summaries cannot enter via its gap index
  or mathematical assumption pool. Dependency routing is semantic; no
  literal `proportional` trigger remains in the Python reviewer. A
  qualitative procedure is distinct from an asserted quantitative
  dependence. `proof_refs.validate_dependencies` is used in scoped
  production to check the declared outline graph; that does not certify
  that every prose inference follows from its predecessors.
- The scope decision replaces the redundant admission call in the new
  candidate. Invalid qualitative proposals can earn a second candidate;
  unresolved worked or mathematical challenges require separate,
  cited support or a negative/uncertain judgment. The frozen `749316d`
  run cannot qualify: its first 15 v2 receipts had 7 matches, 7 false
  rejections and 1 withhold, with no false acceptances or reviewer errors.
  The 306 timed calls in that partial result totaled about 11,491 seconds.
- The simpler `v8` arm uses the exact same v2 focused bundles and pinned
  context. Four additional, independently authored development controls
  pair an unbound variable with an explicit premise, and an unsupported
  applicability inference with a supported nonnumeric conditional.
  Predict that the amended scoped reviewer will retain the explicit
  premises and withhold when support remains unresolved, while matching or
  beating `v8` on the paired set. Workstation results are pending.
- Story handoff now explicitly passes the profile sealed by the gate
  through initial review and every repair review. Switching from repaired
  controls to the original cohort requires the repair receipts and exact
  original hashes.

The earlier reasoning diagnostic need not be repeated: A (off/JSON)
2/7 verdicts, 0/3 defects named, median 47.23 s; B (off/text) 4/7,
0/3, 43.07 s; C (on/JSON) 4/7, 2/3, 212.63 s; D (on/text) 4/7,
2/3, 212.55 s. All 32 main responses completed, all 16 JSON contracts
passed, and all 16 separate extractions preserved the underlying verdicts.
Reasoning-on cost about 4.5–5× at the median without improving on the
reasoning-off text verdict score. Production remains reasoning-off with
structured responses; no extra formatting call.

Full v2 qualification, independent repeats and unseen validation remain
pending. Reserved packets and labels remain unopened. The saved-brief and
story stages stay gated. The present misses do not yet isolate a local
model-capability ceiling from orchestration; the simpler comparison and
the paired structure checks are the next evidence.
