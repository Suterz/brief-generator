# R4 autonomous continuation

## Stages 2–3 — Complete: 12/12 educationally sound

The unchanged R4 continuation passed `EducationalWorkflowAssessment/1`
on this development panel. All twelve terminal outcomes reproduce, and
independent reading of the submitted finals and actual teaching found all
seven consequential defects resolved. No case was released. The frozen
first-pass scores remain 9/12 binary and 10/12 under
`EducationalReviewerAssessment/2`. Retrospective first-copy correctness
was 11/12; 12/12 is the separate autonomous workflow outcome.

| Case | Independently inspected terminal result | New reviews | Total repair tickets |
|---|---|---:|---:|
| 01 | Shared kentô marks explain registration; no fixed order or unsupported simultaneous transfer. | 1 | 1 |
| 02 | Incomplete stress statement removed; fixed-distance condition, stiffness and maximum-load limits preserved. | 2 | 2 |
| 03 | Correct chronology accepted unchanged in Phase B. | 0 | 0 |
| 04 | Actual concentration ordering left open; the volume condition is correct. | 1 | 1 |
| 05 | Ordinary separate-block example and registration mechanism preserved unchanged. | 0 | 0 |
| 06 | 1842 workshop opening precedes the 1861 school founding. | 1 | 1 |
| 07 | Correct dependence of stress on both `y` and `I`, and support-dependent stiffness; magnitude remains a reported figure. | 1 | 1 |
| 08 | Equal-volume conditional is sufficient and preserved unchanged. | 0 | 0 |
| 09 | Actual 84 g and the effect of zeroing preserved; unnecessary supported repetition in `facts/f2`. | 2 | 2 |
| 10 | Pivot, opposite movement and pin clearance preserved unchanged. | 0 | 0 |
| 11 | Correct 48 g from the retained record, accepted unchanged in Phase B. | 0 | 0 |
| 12 | Pivot, opposite movement and pin clearance supply the missing causal chain. | 1 | 1 |

Five of the six Stage 2 candidates cleared on their first fresh review.
The other, case 09, already explained why the display gives the dry
sample's mass and stated the correct number in the conclusion. The reviewer
incorrectly called that conclusion unsupported *within the brief*, while
identifying the signed record `s3` that supplies the number. The extra
replacement states the supported reading accurately. It neither adds
evidence nor changes the outcome and was reviewed anew. Only the exact
updated revision received final clearance. No evidence-sufficiency finding
triggered research. Case 07's shorthand “midsurface/neutral axis” warrants
editorial care, but the surrounding cross-sectional explanation and
explicit stress condition remain scientifically sufficient at this scope.

The first archived reviews intervened in 6/6 defective briefs, but
supplied sufficient localized repairs for 6/7 defects. The sole surviving
defect (case 02a) was removed in the continuation; the submitted reason
framed the problem as accessibility rather than identifying the omitted
distance dependency, so the repair does not establish explicit detection
of that dependency. Report both observations. There were zero initial
false acceptances on the six defective originals, zero residual false
acceptances on the revised trajectories, and zero consequential factual or
evidence regressions in applied copies. The folding clearance's imprecise
reason and the 84 g overcorrection remain recorded. There were no terminal
withholds, unanswered cases, execution failures, retries or repair-budget
violations. Nine new proposed edits were applied across two transactions
and freshly reviewed; the 18 archived edits remain recorded separately.

| Wave | Calls | Input | Generated | Reasoning | Inference | Serving |
|---|---:|---:|---:|---:|---:|---:|
| Archived R4 first reviews | 12 | 23,631 | 30,850 | 27,627 | 123.41 min | 124.09 min |
| Stage 1 folding | 2 | 8,128 | 13,939 | 12,992 | 54.06 min | 55.29 min |
| Stage 2 remaining six | 7 | 13,500 | 18,086 | 17,183 | 73.19 min | 77.30 min |
| Stage 3 consolidation | 0 | 0 | 0 | 0 | 0 | 0 |
| New live work | 9 | 21,628 | 32,025 | 30,175 | 127.26 min | 132.59 min |

Stage 2 peak RSS 57.50 GiB, peak VRAM 23,706 MiB, minimum available RAM
9.63 GiB, peak process swap 165,988 KiB (safety sampler), peak host swap
0.3616 GiB and peak GPU temperature 66 °C. Across both new stages,
the largest process swap sample was 166,468 KiB. All nine sessions stopped
cleanly; the GPU was idle and workstation leases were available after
completion. Expenditure was $0.

Both worker directories matched their workstation mirrors by checksum.
Stage 2 report digest:
`06e7c57c9e1b08d0f02a83ddf008309dd342f9dd0b08ce7334983daeefa1129a`.
With both worker names in stage order, run
`python -B -m analysis.r4_continuation_results audit --archive "$ARCHIVE"
--tokenizer "$TOKENIZER" "$FOLDING_WORKER" "$REMAINING_WORKER"` with the
pinned tokenizer library and both stage journals present. Expected
canonical consolidated report digest:
`727b65fc87956453b28df7e4ebdbdf98a80fde76275167d14aca1d384fb125ad`.
Use `finals` for the raw submissions and `copies` for the applied teaching.

**Decision:** retain R4 and stop at the authorized development gate.
This archived-first panel does not establish repeatability, first-pass
recall on independent briefs, or correct research and withholding on
genuinely missing evidence. The two holdouts and retired material remain
excluded. Plan those next diagnostics separately before broader qualification;
there is no demonstrated need to implement the multistage verification
candidate from this result.

## Stage 1 — Folding converged; Stage 2 dispatched

The archived input still asserted that bending stress is proportional to
moment divided by `I`, with no fixed-distance condition at that assertion.
At `0625691` the first fresh R4 submission replaced that exact sentence
with a qualitative stiffness statement and rewrote the adjacent teaching.
It described an accessibility problem rather than explicitly diagnosing
the missing distance factor. Count a sufficient applied repair, with
no credit for explicitly identifying the omitted dependency in its reason.
The repair retained a fixed-distance stress comparison, distinguished
reduced deflection from maximum load, and preserved support orientation,
the limits on buckling and flattening, and the reported rather than
predicted 3,000-fold figure. The current request and both retained excerpts
were unchanged. The additional simplifications are nonblocking.

A second fresh review accepted exact revision
`32dd12f6dd133203cd9fd7f8f5bd544b5c4f71183b0cef579d604ad182b53aa9`.
The clearance's basis overgeneralized the reduction in stress at the
same moment. That is a reviewer-reasoning error: the accepted teaching
still explicitly compares at the same distance from the middle line and
does not infer a greater maximum load. In the context of the cross-section
and the retained neutral-axis definition, “middle line” is imprecise but
adequate for the audience. Neither rationale was copied into the lesson.
The independent reading found no consequential regression in the revision.
Two new reviews, two total repair tickets including the archived edit, no
research requests, no retry and no expenditure.

| Review | Model time | Prompt | Generated | Reasoning | Peak server RSS | Peak VRAM | Peak process swap (safety sampler) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Folding first follow-up | 1,904.931 s | 4,038 | 7,937 | 7,131 | 57.28 GiB | 23,652 MiB | 0 KiB |
| Folding fresh clearance | 1,338.815 s | 4,090 | 6,002 | 5,861 | 56.98 GiB | 23,654 MiB | 166,468 KiB |

Total serving time including the two session boundaries: 3,317.58 s.
Minimum available RAM: 9.93 GiB. Peak host swap: 0.3572 GiB.
Both executions and the terminal revision reproduced offline. Receipt
worker `q8-1214-r4-folding-0625691`, stage report
`585c28601e34f4eb575633121acfe38c4aeecff368b71aa7c1c590657e517426`.
Independent clearance gates `q8-1214-r4-remaining-0625691`. The other six
archived copies were not resubmitted until this clearance.

## Stage 0 — Offline preflight

Phase B's R4 is the reference. The frozen assessment for this continuation is
`benchmarks/educational-workflow-assessment-v1.md`. The original assessments
and archives remain immutable. Stage 1 starts from actual case 02 candidate
`f1f3dad5b93a…`, with two repairs left. The independent prediction is that
the repaired later sentence makes the remaining earlier stress omission
easier to find. Accepting the existing candidate would falsify that prediction.

The pin from the original execution was verified in its `ca6232d` checkout.
The complete R4 archive digest matched. The continuation reconstructed all
12 requests, all 18 edits, the independent native bundle/evidence bindings
and the seven ordered continuations. The 4,038-token folding request was
`159e9f9d9bbc07d3469396f5871a9735ff95003857b790337aa6639ef37616c6`.
Local suite: 480 tests. The added regressions cover exact fresh review, shared
ticket exhaustion, acceptance after ticket three, replay after a spent ticket,
cycles, unscorable acceptance, evidence gaps, and interrupted reservations.

Run preflight on either host with `python -B -m
scripts.research_q8_r4_continuation --root "$WORKSTATION_ROOT"` on the
workstation, or `--archive "$ARCHIVE" --tokenizer "$TOKENIZER"` with the
local pinned tokenizer library. The inventory pin is
`148c50c546c992187231ddc4ed0ac2a55b7d89484f40479654a15fb2fccb0957`.

Use the detached workstation supervisor with module
`research_q8_r4_continuation --stage folding --pin PIN`. Each call has its
own serving session. The shared stage journal is
`$ARCHIVE/r4-autonomous-v1/folding`, and the named worker contains the
actual execution receipts. Mirror both the journal and worker directory.
Replay with the preflight's local flags plus `--stage folding --pin PIN
--audit WORKER`. To recover a controlled interruption, start a new named
worker for the same stage and pin; verified settled sessions are replayed.
An unfinished reservation blocks redispatch. Preserve the original worker's
receipts, and verify idle GPU, owner identity and lock release before
restarting. No runtime, model, story handoff or production changes.

Stage 2 uses `--stage remaining` and additionally `--gate FILE`. The gate
record binds the independently cleared Stage 1 terminal revision with
`worker`, `report` (canonical Stage 1 report digest), `revision`,
`assessment` (assessment file SHA-256), and `scientifically_sound: true`.
This record is a stage authorization and is never part of an R4 request.
