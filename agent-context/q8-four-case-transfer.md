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

## Offline preparation while the runtime control runs

The application ablation freezes the four unaltered user messages from
`q8-json-20-37d9bf9`. The `original` arm checks the archived preflight;
`guard` adds only the delimiter instruction about the difference between
a label and a fixed input; `proof-first` changes only the order of the
existing schema properties so `results` precedes `findings`. The
constraints and entailment thresholds are unchanged in the order arm.
Preflight and generation preserve the same schema order at the byte
level. Store the rendered prompt, token IDs, exact completion request and
observed final member order. The wire-order test is offline; a
Tandem generation must confirm that the intended order takes effect.
Select the sharing configuration after grading the runtime comparison;
do not automatically queue either intervention.

Prediction: evidence-first serialization lets the model state the
actual case premises before committing to an empty findings list. The
guard may independently improve distinction between presence and
strength. Neither effect is established until the negatives get
sufficient fixes and both positives still pass against an exact JSON
control. If neither addresses the same semantic miss, do not put more
fields into that contract.

The offline decision control demonstrates a narrower property: once an
admissible, result-changing rival has been independently assessed, an
additional support record does not erase it. An excluded rival alone
does not prove a claim, and an unresolved transfer remains visible beside
an established example defect. This is a provisional reducer over
already checked observations; it does not yet validate model-generated
entailment or run in a gate. Verified 157 offline tests and confirmed the
four frozen packets and single-variable ablation requests are intact.

## Runtime comparison result — `q8-runtime-repeat-973ae21`

All four requests matched the archived delimiter input and render
hashes, fit the same reservations, and completed with verified native
reasoning. Both arms accepted the valid acoustics brief and detected
the free amplitude at `example/result[1]` in the flawed one. Both
counterexamples kept the listed frequencies with weak nonzero upper
harmonics. Both proposed repair fields began with “Specify that …”.
The fixed-share answer includes a usable conditional inside its
editorial directions; neither whole field is a sufficient drop-in
replacement. This is 2/2 correct judgments in each arm, not two
complete strict passes. No final or reasoning text was byte-identical
to the archived counterpart.

| Two calls per arm | Auto | Fixed decode/prefill |
|---|---:|---:|
| Model-call seconds | 3,138.67 | 3,164.78 |
| Reasoning tokens | 11,401 | 12,893 |
| Peak process RSS | 57.50 GiB | 57.49 GiB |
| Peak process swap | 0 GiB | 0.12 GiB |
| Peak device VRAM | 23,694 MiB | 23,694 MiB |

No API spend or caps. The result demonstrates no semantic benefit from
switching placement policies; one run per arm does not establish
reproducibility. Retain `auto/auto` for the next ablation to match the
baseline. Use the same setting for both arms and grade the live original
control as well as the intervention. Return to runtime isolation if the
unchanged original control exhibits material decision drift. Provisional
research criteria still require a clean, sufficient four-case first
pass and a fresh repeat before 1214.
