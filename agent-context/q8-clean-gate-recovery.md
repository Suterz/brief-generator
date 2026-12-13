# Q8 clean-gate recovery and current experiments

## Iteration 1 — clean run and format-only recovery, 2026-12-13

**Initial state.** The original exact transfer scored 1/12 with its
strict parser and 10/12 after presentation-only recovery. Targeted
changes caught amplitude and citation ownership. The fresh transfer
was 6/8 with an explanation ownership conflict, then 8/8 after
the boundary replay. These were not clean qualifications.

**Recovery.** The PC-side collector was canceled, but the detached
workstation worker finished all clean-gate suites. Recovered raw,
config, verification and final receipts into
`qualification-receipts/q8-clean-20-2954717/`. The workstation was
idle with both orchestration and GPU locks free at inspection.
Approximately 697.09 GB SSD available. The detached development
queue held, recorded five discrepancies, and ran no development
inference. Remote worktrees were clean. The local `/tmp` checkout
was absent on return; restored the pushed research branch without
touching remote worktrees or attempting to reconstruct earlier
uncommitted runtime work. Existing verified weights, both sealed
holdouts, and the 35-case benchmark were untouched.

**Results as submitted.** **15/20 strict**: 6/10 valid accepts,
6/7 material repairs with sufficient proposals, and 3/3 sufficient
citation-only repairs. The seventh material defect was detected
with an adequate factual-role proposal but lacked a parsed
explanation result. Five incompletes; zero unsafe acceptances,
incorrect substantive rejections, or execution failures. Case
`history/brief-03` (valid acoustics) and compact `transfer-03`
(valid lighting), `transfer-06` (flawed sorting), `transfer-07`
(valid watercolor), and `transfer-08` (valid archive) were the
five misses. The eight fresh cases all passed. The flawed historic
acoustics brief received a sufficient amplitude-condition
correction and both expected projection citation bindings were
present. Compatible duplicate proposals were reviewed together.

**Failure analysis.** Compact `explanations-batch-2` emitted
`CHECK|case|…` rather than `case|CHECK|…`, and likewise for its
other records. The case identities and fields were intact; the
reader interpreted `CHECK` as an unknown case and rejected all
four obligations. The valid acoustics application had the exact
example results, gave stated controlling premises, provided its
two ordinary evidence checks, and ended CLEAR. Its worked-result
lines had four fields instead of five; the contrast field was
actually missing, not merely reordered. No call hit its context,
reasoning, or client limit.

**Intervention and improvement.** Accept type-first batched records
only when the type is known and the case ID is exactly one of the
assigned cases. Do not normalize field content or accept unknown
identities. All four compact rows then parse and independently
grade correctly from the original saved output, with no new call.
The original run stays 15/20; the offline format-only result is
**19/20** (9/10 valid, 10/10 genuine defects with sufficient
proposals, no erroneous acceptance or rejection; valid acoustics
incomplete). The separate `format-replay-offline/` receipts preserve
that recovery. It does not satisfy the clean 20-case gate.

**Cost.** 33/33 primary and adjudication calls completed with
verified native reasoning, 173–8,868 reasoning tokens. Model-call
time 38,880.81 seconds (10h48m01s). Minimum reserved context
headroom 5,607 tokens. Peak process RSS 58.23 GiB, device VRAM
23,850 MiB. No new API spend or inference for the offline replay.

**Next.** The matched valid/flawed acoustic pair will test whether
an explicitly sourced stated premise needs a redundant per-result
counterexample. Require the complete exact result sentence, a
stated controlling condition or evidence, and both usual scoped
CHECK records. Require an explicit compatible counterexample
whenever a determinant is reported missing. This is a change to
one task's proof contract; no allowance or case content changes.
Prediction: correct clear on valid acoustics, sufficient amplitude
repair on the matched flawed version; a genuine omission or
unsupported correction still fails. If both work, freeze the
corrected configuration and independently verify it on a new
clean 20-case run. Stop for the report before any expansion.

## Iteration 2 — conditional worked-result proof

**Initial state.** 15/20 original clean, 19/20 with display-only
recovery; valid acoustics was the only remaining incomplete.

**Failure analysis.** Its complete exact RESULT sentences and
stated premises were present, as were both ordinary scoped CHECK
records, but the model omitted the separate contrast on each RESULT
line. A result whose determinant is actually supplied does not
need a repeated hypothetical just to pass the response contract.
The flawed twin remains a mandatory material control.

**Intervention.** Only the application prompt and parser changed:
the full exact result and the stated premise/authorized evidence
remain mandatory; MISSING still needs a concrete counterexample
that obeys the actual assumptions. Both ordinary scoped CHECK
records remain mandatory. Neither case packet, the recorded
ambiguity policy, nor inference settings were changed.

**Results and improvement.** `q8-result-contract-7430175`: the
application pair improved **1/2 to 2/2 verified-correct**. Valid
acoustics cleared and supplied evidence for the fixed relative
amplitudes. Flawed acoustics identified negligible upper components
as a counterexample at the same frequencies and comparable
loudness, and proposed a sufficient amplitude-conditional
replacement. No false acceptance or rejection. This is a matched
task check, not a clean 20/20 outcome.

**Cost.** Both captures verified native reasoning (5,457 and
4,799 tokens; at least 5,699 context headroom). Model-call time
2,860.76 seconds (47m41s); peak RSS 57.41 GiB, device VRAM
23,692 MiB. No additional API expense.

**Next.** Freeze the deterministic type-first/case-first adapter
and this conditional proof contract in a new full clean 20-case
run. Keep source snapshots, other role wording, ownership,
grouped repairs and selective adjudication fixed. No reused
answers, retries, expansion queue, or sealed holdouts. Stop and
report if the clean gate meets 20/20.
