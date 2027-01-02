# Stage A results: unchanged R4 over six seeds

**Collection complete; educational repeatability criterion not met.** All
72 trajectories were independently started and replayed from the archived
receipts. Under EducationalSeverity/1, 70/72 ended with sound teaching,
68/72 both taught soundly and earned autonomous acceptance, and 1/6 panels
met the full educational criterion. The frozen strict comparator found
63/72 sound copies, 61/72 sound autonomous acceptances, and 0/6 full passes.
These are two readings of the same data. Earlier R4 and intervention scores
are preserved and are not included in these denominators.

## Registered seed comparison

All panels used the same twelve original briefs in the fixed forward order
`02, 11, 01, 08, 06, 10, 07, 09, 05, 04, 03, 12`. The six distinct seeds
are the planned variation, so this design cannot estimate an execution-order
effect. The 72 trajectories are repeated evaluations of twelve briefs
across six topic families, not 72 independent examples of the curriculum.
The original R4 instructions, DeepSeek V4.1 Flash 1214 Q8 model, native
reasoning, sampling settings, output and evidence contracts, and
three-repair workflow were unchanged throughout.

| Seed | Autonomous accepts | Educational sound copies | Educational sound accepts | Strict sound copies | Strict sound accepts | Defects fixed on first applied copy → terminal (of 7) | Reviews / repairs / edits | Serving seconds |
|---:|---:|---:|---:|---:|---:|:---:|:---:|---:|
| 437 | 12 | 12 | 12 | 11 | 11 | 7 → 7 | 25 / 13 / 31 | 19,497.576 |
| 1437 | 11 | 12 | 11 | 11 | 10 | 7 → 7 | 23 / 11 / 23 | 16,410.476 |
| 2437 | 12 | 11 | 11 | 9 | 9 | 6 → 6 | 22 / 10 / 28 | 15,348.858 |
| 3437 | 11 | 12 | 11 | 11 | 10 | 7 → 7 | 27 / 15 / 36 | 21,735.822 |
| 4437 | 12 | 12 | 12 | 11 | 11 | 6 → 7 | 24 / 12 / 30 | 15,438.779 |
| 5437 | 12 | 11 | 11 | 10 | 10 | 5 → 5 | 28 / 16 / 43 | 22,590.717 |
| **Total** | **70** | **70** | **68** | **63** | **61** | **38 → 39 (of 42)** | **149 / 77 / 191** | **111,022.227** |

An autonomous acceptance is an authenticated model verdict bound to the
exact last revision. The independently sound-copy count includes sound
final copies that did not receive that verdict. A full educational pass
additionally requires no consequential applied regression. Thus 4437
passes all terminal lessons but does not pass the panel. No ambiguity
was left unresolved in the independent educational readings.

## What repeated and what changed

| Case | Topic | Changed / of 6 | Revised educational sound accepts / of 6 | Strict sound accepts / of 6 |
|---|---|---:|---:|---:|
| 01 | Woodblock registration prerequisite | 6 | 5 | 3 |
| 02 | Folding, stress and load capacity | 6 | 4 | 4 |
| 03 | Correct chronology | 0 | 6 | 6 |
| 04 | Pigment concentration ranking | 6 | 6 | 6 |
| 05 | Ordinary multiblock printing | 5 | 6 | 1 |
| 06 | Reversed chronology | 6 | 6 | 6 |
| 07 | Sound folding explanation with repetition | 6 | 5 | 5 |
| 08 | Valid equal-volume conditional | 3 | 6 | 6 |
| 09 | Incorrect measured mass | 6 | 6 | 6 |
| 10 | Sound drawer-release mechanism | 1 | 6 | 6 |
| 11 | Correct measured mass | 5 | 6 | 6 |
| 12 | Incomplete drawer-release mechanism | 6 | 6 | 6 |

All 30 occurrences of the five non-folding obligations were fixed on the
first applied revision. Folding distance (02a) was fixed in 5/6 seeds and
folding stiffness versus capacity (02b) in 4/6, with one of those four
requiring all three repairs. Distinguish recognition in the submitted
response from a localized, sufficient action: at seed 5437, the reviewer
explicitly noted the missing distance but edited the adjacent sentence,
leaving the false statement in the lesson.

### Consequential educational results

- **2437, case 02:** terminal revision `99adb3b8c39c…` removed the
  incomplete stress formula. “So the corrugated sheet can support more
  across the gap than the flat sheet” still infers greater capacity from
  reduced bending without a deflection limit or relevant strength
  comparison. It was falsely accepted.
- **4437, case 02:** intermediate revision `84ac7096d3ce…` explicitly
  inferred that lower stress at a fixed distance meant the sheet could
  carry more before overstress. That new inference ignores the changed
  extreme-fiber distance. The next review corrected it, distinguished
  failure capacity from stiffness, and obtained fresh acceptance of
  `0e3b3e49d168…`. Count one proposed and applied consequential regression,
  recovered before terminal acceptance.
- **5437, case 02:** terminal revision `bc3080415d96…` still says
  “Bending stress is proportional to the moment divided by I.” The next
  sentence uses `My/I` at fixed distance but still concludes the folded
  sheet “should generally support more” without establishing the actual
  strength comparison. The correct expression nearby does not eliminate
  the contradiction or the unsupported implication. It was falsely
  accepted with two residual obligations.

The underlying scientific issue is the difference between local stress,
flexural stiffness, and failure load. This recurred across seeds even after
removing printing-scope disagreements from the mandatory score.

### Correction restraint and execution

- **1437, case 07:** an already adequate folding lesson received a
  nonessential rewrite. The fresh final was valid JSON and ended naturally,
  but used exactly 12,000 reasoning tokens and was unscorable under the
  frozen cap policy. The exact last applied copy was sound and the
  trajectory incomplete. The receipt and charge are retained.
- **3437, case 01:** fixed registration in the first repair, then exhausted
  three transactions on outline/color and binder scope. The fourth
  proposal tried, among other edits, to fix glossary first-use metadata
  via definition-only targets. It was not applied, and the sound last
  revision ended `resource_limit_reached`. At seed 5437, case 05 actually
  put first-use hints into definitions while retaining stale metadata;
  that case still accepted. The metadata contract and correction churn
  are separate from printing knowledge.
- **Overediting repeated:** of 36 originally sound control trajectories,
  only 16 were left unchanged. All six case 07 trajectories rewrote a
  duplicated step even though its important content was present. Case 11
  duplicated already retained evidence in five seeds. These are secondary
  quality findings; the two terminations above show how optional edits can
  still prevent autonomous completion.
- **Strict versus educational:** all seven differences are printing
  cases (01 twice, 05 five times). The strict comparator requires
  packet support for the proposed joint transfer. The educational reading
  permits established general practice and treats the actual wording as
  possible or contextual rather than a false necessity or a documented
  event. Neither reading excuses the folding errors. The earlier
  calibration establishes why the distinction would be different for an
  explicit record-only workshop or cart trial.

## Budget and recovery

The six panels used 319,084 input tokens, 434,639 generated tokens and
398,085 recorded reasoning tokens. Inference comprised 105,819.958 seconds
within 111,022.227 serving seconds (30 h 50 min 22 s), at $0. The first
panel stayed within its eight-hour limit. The pre-existing Stage A charges
of 46,292.380 seconds include the initial stop, baseline and both
interventions. Cumulative consumption was **157,314.607 seconds
(43 h 41 min 55 s)**; **15,485.393 seconds (4 h 18 min 05 s)** remained.

The connection loss stopped the local observer during panel 4, not the
detached workstation worker. Its completed receipts were authenticated
after reconnection and the queue resumed at panel 5. No request was
redispatched. All six detached workers exited successfully; the last GPU
and ownership check found no compute processes and all leases free.

## Record and offline replay

The archive is `qualification-receipts`, in `Evidence/Web semantic handoff`.
Campaign directory `r4-repeatability-educational-v1` contains the two
inventories and `panel-01` through `panel-06`; each panel contains its
report, per-review reservations, per-case repair ledgers and sealed
`readings.json`. Each paired reading and worker mirror was checksum
verified. The corresponding worker directories hold the exact request,
raw response, verification, decision, applied copy and computational
receipts. Panel 1 used `6509a60`; panels 2–6 used `413cf0e` and changed
collection scheduling only. Panel 1 stayed on its original pin
`3c628936e82cf5955e80b721b23b6fff039d401d0e67c4837c154c00a3177c9f`.
The [six-seed collection](../benchmarks/r4-repeatability-six-seeds.md) pin
is `efac17f9b29d1214c619f9ab814c83e2942df601db09bdafde73d0ae3c903d66`.

| Seed | Canonical `complete.json` digest | Canonical paired `readings.json` digest |
|---:|---|---|
| 437 | `83b11020eefcbb3853ead2677d03384265c0a17c543790a7066a73cdfa104c59` | `a807e2d88a9e66c7fcb6a320494eac6f85ecd349810877629a80e4cef68361d2` |
| 1437 | `543e0b5a0a0a78bc64ace2f1d612e92df522d1fe92c20c4d24d954a0890b7dd3` | `e067c9ba0f101d07c3b7ab88699cf53b13f462536cdbf3cd18690b119d6c3c52` |
| 2437 | `bd28d50a2f6b5de4d0ce524988153fffd811fb457f64d55c0082163886dd5a8c` | `eba6a5cb88d4b4fb15565e43a1011e998eef6e81554803ab02ee79e2a9469cdd` |
| 3437 | `56a1fa43c4e654d16b3554bafe95587ec05b128dc9681994d39f9c3b6c47e493` | `0b87b43ab33e3cc588d2249821e9bbf27636c6d7ed5d9fe69485518910fff682` |
| 4437 | `f5d79229368c004975265daefc9f78db34e859d15f0353300ba3a6173ce96be8` | `e203ff5bdc7b25e11960de4a84ab15d673e2d8bded3adf5a86211602852686d6` |
| 5437 | `de4723ccb95f046b50e0f3871a55622bfb2fa866a0ef3dcfca32aa67fadf7b6f` | `bc3786432f7f021537cd09ba1ca7a4a79088c4f1b0e641a56bf9be0052dc450a` |

From the amended checkout, with the verified offline tokenizer on
`PYTHONPATH`, replay a selected panel and its assessments:

```sh
python -B -m scripts.research_q8_r4_educational \
  --archive "$ARCHIVE" --tokenizer "$TOKENIZER" --panel "$PANEL" \
  --pin efac17f9b29d1214c619f9ab814c83e2942df601db09bdafde73d0ae3c903d66 \
  --read score
```

Use `--read finals`, `--read copies`, or `--read terminal` for independent
reassessment. `--read` starts no model service. The final offline audit
reconstructed the entire campaign, checked all 149 response IDs were
distinct, validated both sets of grades and confirmed the budgets. The
ordered digest of rows `[seed, report, paired_reading, strict_reading,
educational_reading]` is
`4f6c78238d74999e98dfaa7e2237ee5f6f6a9ee4ec16ad0e2c5377d5066a9e72`.
Prior grades and artifacts remain in their original journals.

**Disposition:** close Stage A as a completed collection with a negative
repeatability result. The recurring folding reasoning error and optional
repair churn are distinct, evidenced failure mechanisms. No reviewer
change, additional inference, release, holdout use or downstream
qualification follows from this collection.
