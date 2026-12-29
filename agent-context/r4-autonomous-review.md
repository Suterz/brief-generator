# R4 autonomous continuation

Phase B's R4 is the reference. The frozen assessment for this continuation is
`benchmarks/educational-workflow-assessment-v1.md`. The original assessments
and archives remain immutable. Stage 1 starts from actual case 02 candidate
`f1f3dad5b93a…`, with two repairs left. The independent prediction is that
the repaired later sentence makes the remaining earlier stress omission
easier to find. Accepting the existing candidate would falsify that prediction.

## Offline preflight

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
