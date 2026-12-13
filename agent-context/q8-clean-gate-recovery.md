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
