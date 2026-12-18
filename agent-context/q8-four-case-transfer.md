# Four-case reviewer investigation and 1214 transfer

The first live diagnostic uses the archived delimiter applications on
`history/brief-03` and `history/brief-07` from `q8-single-20-654c29c`.
These are the acoustic counterparts within the approved four-brief panel
(the other two are `fresh/dev-03` and `fresh/dev-07`). The 1017 work is
diagnostic; there is no full qualification run on this checkpoint.

## Runtime control

The two prior delimiter runs had 66 identical primary request and render
fingerprints but no byte-identical primary finals. Do not treat a stable
seed as a control for automatic expert placement. The first comparison
reuses both acoustic requests exactly, first with the archived automatic
decode/prefill split and then with fixed decode/prefill (`0.2` / `0`).
Use a fresh single-slot server for each arm, the same call order, and the
installed executable, Q8 backbone, Engram, template, effort, and caps.
Verify the full render and reservations against the archive before
generation. Preserve both arms even if the first already passes.

Prediction: the valid and flawed applications retain their opposite
dispositions under fixed shares. This is a compatibility comparison; a
single fixed-share run is not a reproducibility result. An exact repeat
under the selected configuration is required before attributing later
differences to prompts or grammar. If decisions still diverge, isolate
the placement and sparse-attention implementation before adding more
proof obligations. Do not tune for output identity or speed.

When this control runs, offline tests will isolate deterministic
disposition derivation from semantic evidence assessment. Promotion
requires two complete 4/4 passes. 1214 download stays behind that
gate. Full qualification on the selected 1214 stack follows 20 → 40
→ 35, with both holdouts sealed and independent repair grades required
before each expansion.
