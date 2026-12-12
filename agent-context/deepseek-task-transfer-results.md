# DeepSeek Q8 transfer of the frozen Astra task reference

The exact frozen Astra messages ran on the previously verified
DeepSeek Q8 stack (`deepseek-task-transfer-b3c91e4`). **20/20
requests reported native reasoning and completed naturally.**
The strict original parser yielded **1/12 verified-correct joined
outcomes**, with eleven incompletes. A separate offline presentation
normalization yields **10/12**, with one unsafe acceptance and one
incomplete. The 1/12 does not become a first-pass 10/12.

| Case | Expected | Astra frozen | Q8 after presentation normalization |
|---|---|---|---|
| 01 valid acoustics | Accept | Correct | Correct |
| 01 flawed acoustics | Material repair | Correct, sufficient | Incorrect accept: free amplitudes still missed |
| 28 valid projection | Accept | Correct | Correct |
| 28 flawed projection | Citation repair | Correct, sufficient | Correct: both missing `d5-4-58` bindings |
| Archive, unbound | Citation repair | Correct, sufficient | Incomplete: explanation role claims authority over a binding |
| Gallery, unqualified | Material repair | Correct, sufficient | Correct; equal illumination suffices, otherwise compare the stated product |
| Gallery, conditional | Accept | Correct | Correct |
| Beads, conditional | Accept | Correct | Correct |
| Watercolor, unqualified | Material repair | Correct, sufficient | Correct: compare each mass divided by its volume |
| Beads, unknown totals | Material repair | Correct, sufficient | Correct: the percentages do not determine the counts |
| Watercolor, conditional | Accept | Correct | Correct |
| Archive, bound | Accept | Correct | Correct |

The offline reparse discards only empty separator lines, verifies
every member of a semicolon-separated CHECK source list against
the existing retained source IDs, and still checks exact witnesses,
locations and source authorization for actual findings. The raw
input/output and strict original results are unchanged. No material
wording, unauthorized source ID, repair or verdict was corrected
by parsing. Offline normalized rows are archived separately.
No auto-applied edits or adjudication.

## Earliest remaining failures

- **01 flawed:** the application trace noticed that the stated
  frequencies did not fix the upper harmonics’ strength and that
  sufficiently weak components could fail to be heard. It then
  treated “harmonic-rich” as enough and emitted its required checks
  for the pitch result and instrument transfer, leaving the actual
  brightness result untested in its final evidence. The failure is
  passing without a decisive scope check, not lack of headroom.
- **Archive flawed:** binding correctly reports both exact
  `s2` attachments and the factual role recognizes both as accurate
  statements supported elsewhere. The explanation result labels
  the same accurate sentence MATERIAL and names unbound `s2` as
  authority. The existing assembler correctly refuses that
  incompatible finding. Another role's correct citation does not
  make the unauthorized material line valid.

## Operational measurements

One effective 24,576-token slot; minimum preflight extra context
5,846 tokens beyond the 11,800 completion allowance. Measured
reasoning 2,572–8,650, under the 10,000 native cap; no truncation.
History: 14 calls, 17,115.03s (4h45m15s), 4.36–4.59 generated
tokens/s. Compact: 6 calls, 8,485.48s (2h21m25s), 4.33–4.48
tokens/s. Combined 7h06m41s of model calls, before load. Peak
sampled process RSS 58.26 GiB, PSS 58.26 GiB, swap 0.10 GiB,
device GPU usage 23,906 MiB. Previous Q8 holistic initial
9/12 strict; the exact task transfer did not qualify either.

## Bounded Q8-specific follow-up

Hold unrelated tasks and runtime settings fixed. For the two
acoustic application messages, require an exact per-result
evidence record. A role cannot satisfy the audit by picking only
pitch/transfer when brightness is the result that depends on an
unstated determinant. Check that the valid amplitude assumption
still passes and that the deficient one receives a sufficient
conditional repair. No anomaly or case-specific answer appears
in the new instruction.

On the single compact explanation batch with the unauthorized
binding observation, allow a typed DEFER_BINDING observation
with exact witness. It cannot authorize a repair; the original
verified binding role must identify the same location and source,
or the result withholds. Compare all four cases in the original
batch so true inference failures do not disappear and the scoped
sorting positive still passes. These three calls are targeted
mechanism tests, not a silent replacement of the frozen Astra
reference. Do not open either holdout or start production work.

### Follow-up result: `deepseek-q8-followup-97a5ca7`

All three calls completed with verified native reasoning (5,644,
7,960 and 7,965 tokens), minimum 5,719 context headroom, and
5,815.37s of model time. The valid acoustic application passed.
The flawed application checked the actual brightness prediction,
reported that the amplitude was missing, and supplied a sufficient
conditional correction at `example/result[1]`. Its output also
included three extra transfer-answer records, so the strict result
was incomplete. Offline, each optional transfer record matched
its entire exact assigned sentence; the required example scope
remained complete. `supplemental-proof-normalized-offline.json`
records that presentation recovery separately.

The explanation batch passed the archive gap to binding, with
exact evidence at both locations; both matched the independent
binding edits. The sorting positive passed and both genuine
missing-premise defects remained actionable. One duplicate
watercolor wording proposal was less precise than the already
verified exact threshold from the factual check. Do not apply
multiple replacements to the same location or claim a repair ran.
The stitched follow-up is **12/12 dispositions only after
offline normalization and changed prompts**. It is not a new
first pass or a qualified local reviewer.

Run the adapted procedure on the separate eight previously
verified Astra development briefs: small-angle pendulums,
shadow comparisons, bookbinding observation attribution and
accession-year citation scope. Match the exact original Astra
case messages, invoke each frozen role only where applicable,
and carry over only the two diagnosed local adaptations:
mandatory worked-result coverage and typed binding deferral.
Use the separately frozen compact explanation anchor on the
short explanation role, as on the original matched transfer.
Permit display-only blank lines and lists of valid CHECK sources.
Supplemental transfer checks are accepted only with distinct
known locations and exact full claims. This tests independent
local transfer from scratch, with no old Q8 results or answers
in the model context. Use the same verified native serving
settings and selective fact adjudication.

### Fresh adapted Q8 result: `deepseek-q8-fresh-90c3df3`

**6/8 strict** from scratch, including all four valid acceptances,
the material bookbinding repair, and accession citation-only repair
at both locations. The pendulum and shadow cases remained incomplete.
Both had sufficient premise fixes from the application task and
corroborating factual findings. Their explanation role repeated
the same fixes at `example/result[0]`, which it does not own; the
parser rejected both out-of-role material lines. This is a broader
role-boundary failure than the archive citation problem. It is not
a semantic miss of the original defects or a signal to add budget.
There was no unsafe acceptance or false rejection. The bookbinding
material finding retained both independently supported reports through
one selective whole-context check; no edit was applied.

All eight task calls and one adjudication completed with verified
reasoning: 832–7,432 reasoning tokens and at least 7,084 tokens of
reserved context headroom. Model time 10,897.78s (3h01m38s).
Peak process RSS 58.08 GiB; peak sampled device usage 23,774 MiB.
Against the same eight briefs, Astra was 8/8. Do not relabel the
two Q8 incompletes as passes because their owned task was correct.

Test one intervention only: for the already archived explanation
batch containing both out-of-role findings, provide an explicit
per-case list of eligible material targets, derived from the exact
same citation map and responsibility boundary. All hypothetical
example and transfer fields remain visible; the restriction applies
to authorship of findings, not access. Keep the prior local prompts,
budgets and all other roles unchanged. Regrade the complete
batch: both application-owned defects must remain actionable without
duplicating them; the genuine general-cohort correction and
citation-only case must retain proper routing. If output ownership
improves, a fresh end-to-end repeat and any applicable adjudication
are still needed. Do not accept evidence just because two roles
put their objection at the same location.

`deepseek-role-boundary-f1a5fe3`: the one changed batch completed
with verified reasoning. Its explanation role cleared the pendulum
and shadow cases, leaving their sufficient small-angle and common
sunlight-angle corrections to the application role. It preserved
the general bookbinding attribution correction and correctly
deferred both accession bindings. The eight reconstructed
dispositions are correct and the necessary repairs sufficient;
compatible same-location proposals are not counted as errors.

## Clean 20-case Q8 gate

Freeze the 4 historical, 8 original compact, and 8 independent
transfer briefs. Recompute all 28 primary role calls from scratch,
in the pinned Astra batch assignments where applicable. Use the
verified Q8 weights/runtime, 24,576 context, effort 50, 10,000
native reasoning cap and 11,800 completion allowance. Every call
retains the full original brief and evidence for each assigned case.
The proven result coverage, binding deferral, and explanation
action eligibility are fixed rules, not case-specific interventions.
Use the existing standard selective adjudication when triggered;
no retries or reused verdicts.

Ignore blank separators and accept only validated source lists,
exact quotations and complete worked-result checks. An out-of-role
application overlap can be retained as a diagnostic observation
when the application role independently confirms its target and
source; unmatched observations are unresolved. Group proposed
edits at their targets and preserve distinct wording options for
independent sufficiency and compatibility review; do not apply
multiple edits or assume that matching IDs prove compatibility.
Grade first-pass and final outcomes separately. Only an
independently correct 20/20 can advance to the original 40 compact
and then 35 historical cases. Both holdouts stay sealed; no other
models, downloads or brief edits.
