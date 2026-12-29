# R4 autonomous continuation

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
