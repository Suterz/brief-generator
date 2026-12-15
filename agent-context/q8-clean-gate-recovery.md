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

## Iteration 3 — clean repeat exposes caps and incompatible wording

**Initial state.** Prior clean 15/20 (19/20 after offline format
replay); the matched revised acoustics application passed 2/2.

**Results.** `q8-clean-20-3e27eda`, no retries or reused responses:
**18/20 correct dispositions** (history 2/4, compact 8/8, fresh
8/8). Both acoustics cases now pass, and no compact case has the
old batch-prefix failure. Nine of ten valid briefs accepted.
All seven material defects and two of three citation cases had
verified matching dispositions. No unsafe acceptance or
substantive false rejection. On independent repair-quality grading,
**15/20 strict**: three correctly detected defects still had
incompatible proposals without a verified single replacement.
Both historical projection variants are incomplete, not scored
wrong semantic decisions.

| Case | Failing stage | Concrete problem |
|---|---|---|
| 28 flawed | Explanations, bindings | Both hit 10,000 reasoning tokens; the binding text names both correct attachments, but the explanation text tries to make the same citation change MATERIAL. |
| 28 valid | Bindings | Exactly 10,000 reasoning tokens despite a correct unverified CLEAR. Multiple sources in one CHECK were comma-delimited, a separate presentation issue. |
| Lighting flawed `transfer-02` | Repair consolidation | Equal incident light suffices; the explanation's “only if … at least as great” incorrectly makes it necessary. |
| Watercolor flawed `transfer-05` | Repair consolidation | The blue mixture may have a greater volume and still be more concentrated if the volume ratio is below 1.5. A competing “only if equal or smaller” rewrite would teach a false rule. |
| Shadow flawed `dev-07` | Repair consolidation | A common angle and level ground justify the estimate; they are not conditions on the lamp post’s actual height. The proposals do not both preserve this distinction and its premises. |

**Failure analysis.** Three requests stopped at the exact
reasoning cap, with short finals, original prompt counts matched,
and 7,572–7,906 extra context tokens after reserving completion.
This is native reasoning exhaustion, not input truncation. The
binding traces repeatedly reconsider which locations belong in
the two CHECK records after identifying the correct disposition.
The explanation trace repeatedly restates the global citation
policy and decides that a binding-only action belongs in MATERIAL
despite its role. For the three material cases, detection and
same-location agreement did not guarantee a compatible repair:
the claims in their replacement fields differ. Do not make all
overlap an error; verify only the disputed wording.

**Cost.** 34 requests, 31 verified reasoning completions; three
cap hits. Model call time 39,975.17s (11h06m15s); peak process RSS
58.25 GiB, device VRAM 23,856 MiB. Minimum reserved context
headroom 5,607 tokens. No API spend. No other model or quantization.

**Next intervention.** On the two exact projection binding
requests, test capacity only: native cap 12,000 with 13,800 total
completion; keep the same 24,576 context and other settings. On
the one capped explanation call, also add the already tested
typed binding deferral adapted to a single-brief response.
Distinguish the explanation result from the capacity-only
comparison. Validate comma-delimited CHECK IDs individually.
Separately, run one batched review of the three conflicting edit
targets. Supply full original briefs and proposals as hypotheses;
require one sufficient replacement per target, preserving
all real conditions. This tests the actual app-level repair
contract, not whether a reviewer can point at the original
error. Independently grade the consolidated wording. Preserve
all first-pass results; no broader qualification or holdout use.

## Iteration 4 — projection recovery and edit consolidation

**Initial state.** Clean repeat 18/20 dispositions and 15/20
strict, with both projection cases incomplete and three disputed
replacement targets.

**Failure analysis and result.** `q8-gate-diagnostics-b4d2d26`:
all four requests verified native reasoning. Replacing only the
three originally capped rows gives **2/2 correct projection
outcomes** (previously 0/2 verified): valid projection passed
and flawed projection retained both independent citation fixes.
The explanation role no longer attempted a material citation edit.
Binding requests were identical to the capped originals; this
repeat used 4,075 and 5,700 reasoning tokens. The explanation,
with typed deferral, used 8,443. All were below the old cap after
replay, so the capacity-only comparison does **not** establish a
causal benefit from the higher cap. It confirms the original
cap hits were variable with the otherwise unchanged requests.

The consolidated replacement response contained three correct
edits, but followed the prompt's literal `CASE` prefix and
triggered an uncaught case-ID lookup. No inference was lost.
Offline, accept one `CASE ` prefix only if the rest is an exact
assigned ID. Keep unknown and incorrect IDs invalid. All three
saved edits then parse and were independently verified:
lighting and watercolor distinguish sufficient conditions from
requirements, and shadow wording conditions the *estimate*
on a common angle and level ground. **0/3 resolved repair
conflicts to 3/3** in this targeted comparison. Neither result
is a clean benchmark pass or evidence of an applied edit.

**Cost.** 5,212.26 seconds (1h26m52s) for four calls, from 2,392
to 8,443 reasoning tokens, minimum context headroom 5,471 tokens
at the tested allowance. Peak RSS 58.08 GiB, device VRAM
23,750 MiB. Zero API spend; parser replay used no inference.

**Next.** Freeze another clean 20-case run with the already
tested 12,000/13,800 reservation, typed historical explanation
deferral, and one same-target consolidation stage only where
verified findings offer distinct replacement texts. Keep the
earlier conditional proof contract, neutral format compatibility,
complete packets and ordinary adjudication. Consolidation
uses the exact original packet and binding, never past benchmark
grades, and cannot return an edit for another location. If it
withholds or fails, leave the brief unverified. Preserve
primary and final results separately. No retry, production
edit, expansion or holdout use; stop for the report if it passes.

## Iteration 5 — completed clean run; citation and edit-binding failures

**Initial state.** Previous clean repeat 18/20 dispositions and
15/20 strict; targeted projection and repair checks succeeded.
The detached workstation run `q8-clean-20-6b113f7` finished
despite a disconnected collector; recovered all raw receipts.

**Results.** 19/20 matching dispositions *before* the new
replacement-selection stage. **16/20 strict final**: 10/10
valid accepts, all ten original defects identified in the raw
findings, and six verified defects with sufficient final
repairs. The other four remained incomplete. No unsafe
acceptance or substantive false rejection. Both acoustics and
valid projection passed; compact **8/8 strict**, including
correct consolidated light and volume comparisons. Previous
shadow-precision conflict was still present as two proposals;
it was not safe to apply both. Below are the four non-passes.

| Case | Failure and evidence |
|---|---|
| 28 flawed | Binding CHECKs use document IDs `d5-4` and `d4-4` instead of exact excerpt IDs. `d5-4` identifies two excerpts, so cannot be silently normalized. The output also requests two unnecessary additions to the introduction and visible relationship. Those claims about elevation height are supported by opening dimensions on a vertical plane; the missing true-size and foreshortening clauses are different. Recorded facts structurally mixes a nonblocking support-elsewhere observation with CLEAR. |
| Pendulum, bookbinding, shadow | Primary findings and exact targeted corrections were detected and verified, but a shared replacement-selection call returned literal `CASE` without any of its three assigned IDs. Two cases even share the same local `example/result[0]` locator. Do not reconstruct case identity from order or subject words. The intended rewrites appear sufficient but cannot enter the clean score. |

**Cost and improvement.** 36/36 calls completed with verified
native reasoning, range 269–10,206, minimum extra context headroom
3,506. Model-call time 41,511.37s (11h31m51s), peak process RSS
58.13 GiB, device VRAM 23,860 MiB. Zero API spend. The cap failures
did not recur. Strict score improved one point; the shared edit
selection identity failure is a new regression.

**Intervention and next.** Keep all raw outputs. Validate a
factual CLEAR alongside evidence-only observations, rejecting
CLEAR with a material change. Test projection binding accuracy
with exact allowed excerpt IDs and a test for the actual missing
proposition after considering all authorized excerpts together.
This targets a semantic over-citation as well as a syntax mismatch.
Reissue only the three failed repair selections, **one brief per
call**, to remove cross-case ID reproduction as a source of
failure. Each still gets full original context and must return
one sufficient edit at its exact assigned target. Keep the
previous native allowance and all other results fixed. A bound
single-case selection cannot be reinterpreted as an outcome for
another case. Grade these diagnostics before any clean rerun.
No expansion, model changes, writes to briefs or holdout use.

**Precommitted decision rule for the running diagnostic.** The
projection comparison must deliver verified CLEAR on the valid
twin and exactly the two necessary `d5-4-58` attachments (to
`facts/f4` and `steps/1[1]`) on the flawed one, preserving the
witness and the original wording. Do not count a new introduction
or visible-relationship attachment as necessary if the existing
vertical elevation and opening-dimension excerpts already support
the sentence. Single-brief repairs must preserve the small-angle
model, the measured bookbinding cohort, and the shared solar
angle/level ground condition for the inferred height, respectively.
Missing case IDs are harmless only in an independently bound
single-brief request; wrong target, ambiguous case, or unverified
reasoning is not.

The `--single-repair` integration is staged for a possible clean
repeat, not yet used in a clean run. Offline tests verify valid
implicit identity on one-case requests, rejection of a different
case or locus, and byte preservation of the user packet when
appending exact binding identifiers. All 140 offline tests pass.
Evaluate the detached `911aa4d` diagnostics before deciding
whether to activate this configuration.

## Iteration 6 — exact citation necessity and single-brief edit results

**Initial state.** The clean `6b113f7` run was 16/20 strict.
Flawed projection was incomplete with two extra citation proposals;
three distinct repair selections were incomplete because their
shared response omitted case identity. The detached diagnostic
was left to finish under its original rules.

**Intervention and results.** `q8-final-contracts-911aa4d`:
5/5 verified under the original positive-reasoning requirement.
The binding task used exact excerpt IDs and tested what existing
evidence already establishes. The flawed projection brief now
received exactly `facts/f4` and `steps/1[1]` additions from
`d5-4-58`; the valid projection brief remained CLEAR. The
separate factual presentation recovery accepted a nonblocking
support observation with CLEAR, without admitting a simultaneous
material rewrite. Each independently bound replacement then passed:
pendulum retained the small-angle condition, bookbinding correctly
attributed four of thirty to the durability-test copies, and
shadow conditioned its estimate on equal sunlight angle and level
ground. No false rejection, repair insufficiency, or protocol
failure in this diagnostic.

**Improvement and cost.** The projection pair is 2/2 verified
instead of 1/2; repair selection is 3/3 instead of 0/3, with no
regression on the valid mate. These are targeted results only:
the original benchmark remains 16/20 first pass. Model time
2,955.35 seconds (49m15s); 387–6,036 reasoning tokens, at least
5,743 tokens of reserved context headroom; peak process RSS
58.14 GiB and device VRAM 23,746 MiB. No API spend.

**Next.** Apply the newly approved one-brief-per-call execution
policy. Keep four responsibilities and complete context, single
edit identity, native reasoning enabled, and evidence-based
checks. No longer require nonzero reasoning telemetry, while
retaining checks for caps, truncated output and incomplete
answers. Recompute all 20 cases without reuse or retries.
Advance to the original 40 only after independently graded
20/20 with sufficient repairs; then to 35 only after the 40
pass. Both holdouts remain sealed. Keep all previous runs intact.

## Frozen single-brief execution profile

The next clean matched run uses 14 historical, 24 compact and 28
fresh primary semantic calls (66 total), plus only ordinary
same-brief adjudication and same-target replacement selection.
All user packets are recovered from the immutably hashed Astra
inputs, extracted without retelling or shortening the brief.
Each primary role receives exactly one packet. The application
role remains structurally inapplicable only when both example
and transfer are absent. The individual explanation role keeps
verbatim scope anchoring, explicit target ownership and citation
deferral; binding keeps the independently tested citation-necessity
check. Replacement selection has exactly one brief and one target.

Native enabled is checked before submission through the full
render and effort marker. Keep the verified Q8 placement, slot
24,576, effort 50, reasoning cap 12,000, completion 13,800,
temperature 1.0 and seed 437. Record zero versus nonzero versus
unreported reasoning separately; zero alone is not an error.
Cap hits, unverifiable completion when usage could hide a cap,
truncation, missing final text, preflight mismatch and semantic
failure remain distinct. This applies to primary, adjudication,
and consolidation calls. No capped or malformed result can
silently authorize release.

Prediction: the single-brief envelope removes ambiguous case
identity errors without dropping evidence or role coverage.
It does not guarantee fewer model errors or shorter total time.
Log each call, suite and final operation separately for time and
accuracy reports. Keep 40 compact and 35 historical execution
gated, even though their frozen loaders are available. The
original two sealed holdouts are never used by this runner.

## Iteration 7 — first clean single-brief benchmark

**Initial state.** The prior clean multi-brief 20-case run was
16/20 strict. Targeted citation and single-brief edit diagnostics
passed, but did not qualify the reviewer.

**Intervention.** `q8-single-20-9290999` froze one complete
brief per primary, adjudication and replacement-selection call.
Kept the four responsibilities, native Q8 settings, role evidence
checks, conditional worked proof and scoped repair grading.
Zero reasoning was not disqualifying by itself; no case was
retried and no verdict reused.

**Results.** **18/20 strict first pass**: historical 4/4, compact
6/8, fresh 8/8. All ten valid briefs accepted; all ten defects
recognized in the verified role outputs; eight defective
briefs had sufficient verified final repairs. No unsafe
acceptance, substantive false rejection, unnecessary blocking
edit, cap hit or execution failure. Notably, both original
projection and both acoustic controls pass. The two incompletes
are:

| Case | Earliest failure |
|---|---|
| Compact lighting negative `transfer-02` | The binding role's two CHECK records combine the evidence and scope contrast within one field, rather than using a second separator. Both actual IDs and evidence are correct; the inference role supplies a sufficient conditional fix. The failed parse prevented verified consolidation from running. |
| Compact sorting negative `transfer-06` | The isolated selector gives a sufficient edit to the only assigned sentence, but echoes `conclusion` rather than `conclusion[0]`. The original field has exactly one sentence. The raw fixed-location check fails despite the unambiguous identity. |

**Offline evidence and next change.** In the separate
`format-replay-offline/` receipt, accept combined evidence/scope
text without inventing a missing contrast; still require two
distinct checked locations and valid source IDs. Verify a
legacy section alias only if it uniquely denotes the assigned
sentence. This recovers both dispositions and the sorting edit
without an extra model call. The lighting drafts are compatible
and sufficient as proposals, but no verified single replacement
was selected in the original run, so offline this is **20/20
dispositions, 19/20 with completed repair selection**. The raw
18/20 remains. Do not silently create an edit or count
unexecuted selection as pass.

Freeze the two format allowances on the single-brief reviewer.
For its isolated repair call, also stop requiring the model to
restate the single assigned target; reject any wrong explicit
target and retain the full original brief and exact locator
in the receipt. Keep the original conditions for verification,
scope, and sufficiency. Re-run every case from scratch before
the 40-case gate. This is supported progress on two specific
protocol obstacles, not another model or budget trial.

**Cost and regressions.** 76/76 calls completed with reported
reasoning; zero-reasoning acceptance was available but unused.
Minimum extra context headroom 3,372 tokens. Model-call
time 44,787.85s (12h26m28s): historical 4h57m54s, compact
3h10m18s, fresh 4h18m16s. Peak process RSS 58.32 GiB,
device VRAM 23,874 MiB. No API spend or offline replay inference.
The prior projection-citation and unlabeled multi-case repair
failures were not reproduced. Both holdouts remain sealed,
and 40/35 have not started.

### Offline parser safeguard (no change to the running gate)

The raw-response audit found one unsafe parser interpretation:
`EDIT|conclusion[9]|reason` looked syntactically like an
implicit-target edit whose replacement text was just `conclusion[9]`.
An explicit wrong locator can never stand in for teaching text.
The narrow guard rejects a bare locator in the replacement field
(even with surrounding display quotes) while leaving the exact
replacement and external target assignment untouched for real edits.

Offline regression tests now cover that malformed response and
other supported locator forms. Replayed all 66 archived primary
outputs and five archived repair selections: all parse with the
new parser, and no previously valid finding or replacement changed.
The offline completeness limit remains 19/20 because one selector
never ran, and the original clean result remains 18/20. The
detached `654c29c` run was not modified or interrupted; use its
own frozen rules for its report. This change spent no GPU time
or API budget. All 144 offline tests passed. No gate expansion.
