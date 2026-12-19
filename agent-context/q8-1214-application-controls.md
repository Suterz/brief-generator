# Application controls for the 1214 migration

## Decision after the 1214 comparison · 20 December 2026

**Return to planning.** The delimiter reviewer (A) passed three reviews,
integrated JSON (B) passed one, and plain science with separate JSON
extraction (C) passed none. All three failed at least one scientific
grounding check on the same acoustic example. A parser or editor that
preserves those judgments will also preserve their errors.

### How much could better recording and writing recover?

This retrospective calculation holds the scientific answers fixed. Give
each a hypothetical lossless record and a perfect final writer. Still
require an executed scientific call, a correct decision, accurate premises
and evidence, a compatible contrast, no unnecessary action and exactly
the right raw targets in the independent assessment. The last column is
an upper bound on **these answers**. No review was changed or combined
with another, and the bound gives no qualification credit.

| 1214 reviewer | Correct decisions / 4 | Grounded / 4 | Verified records / 4 | Sufficient original drafts / 2 | Passed reviews / 4 | Upper bound / 4 |
|---|---:|---:|---:|---:|---:|---:|
| A | 3 | 3 | 4 | 1 | 3 | 3 |
| B | 4 | 2 | 2 | 1 | 1 | 2 |
| C | 4 | 3 | 0 | 2 | 0 | 3 |

| Original case | Passed review | Meets the scientific and raw target checks | Limiting observation |
|---|---|---|---|
| `history/brief-03` | A, B | A, B, C | All three use the explicit amplitude condition. C's index puts headings in claim fields. |
| `history/brief-07` | None | None | A borrows strength from a result label. B cites one result as a premise for another. C misattributes assumptions and treats an example as necessary. |
| `fresh/dev-03` | A | A, B, C | B leaves a required premise blank. C's index substitutes claim IDs for evidence IDs. |
| `fresh/dev-07` | A | A, C | B infers a different angle from a different time. C's index adds an objection to the scenario. |

The same calculation retained 4/4 for each postboot 1017 reviewer and
4/4 A, 3/4 B for the earlier controls. Across both versions the replay
checked 28 distinct scientific responses and their original requests
against the bound grades. See `reports-1214/baselines/application_grounding.py`
and `1214-application-grounding.json` (file SHA-256 `227203d8…`).

### What actually distinguishes each pair?

The question, objective, assignment, evidence, citation map and every
part of the brief outside the worked example match within each pair.

* **Acoustics:** only `example/assumptions[1]`, `example/result[1]`
  and `example/limits[1]` change. The label `harmonic-rich` occurs at
  offsets `[47:60]` of both result sentences. Only the valid assumptions
  stipulate appreciable amplitude and slow falloff. The general rule
  `d1-2-5` relates high-frequency energy to brightness and gives a
  sawtooth-like spectrum as one buzzy example. It supplies neither the
  amplitudes in this comparison nor a universal requirement for buzziness.
* **Shadows:** only `example/result[0]` changes. The valid statement
  limits the calculation to the same sunlight angle on level ground.
  The flawed statement extends the calculation to different angles.
  Ignoring every clause in the result would remove the only distinction.
  The exact same limit on different angles appears in `s1`, `facts/f1`
  and `steps/0[2]`. A literal match alone cannot identify the source's role.

### Next experiment to plan · no calls scheduled

The alternative explanations are that the reviewer fails to find a
useful counterexample or that it finds one and incorrectly excludes it.
In A's first 1214 flawed acoustic answer, the first check already says
that negligible components can leave the tone soft and round. It then
uses the conclusion to exclude that possibility. The earlier `94b2416`,
`2c35904` and `749316d` scoped runs all found the weak-component example.
They lost it at three different decisions: source effect, scope and
admission. Test the disputed relation on its own before designing any
further sequence of reviewers.

**Prediction:** separating “consistent with the setup” from “within the
stated claim's scope” will let the reviewer identify the precise source
of an exclusion. Test one supplied hypothetical at a time against the
complete original user message. Use the same two hypotheticals for
both members of each pair, presented separately. These are prepared
diagnostics. Keep the table, grades, prior judgments, expected locations
and other case outside the request.

| Hypothetical, preserving all other setup details | Valid case | Flawed case |
|---|---|---|
| Keep all four frequencies and use negligible nonzero upper components at matched loudness and duration | Excluded by the amplitude stipulation | Allowed by the setup and within the assertion |
| Remove the three upper components | Excluded by the frequency list | Excluded by the frequency list |
| Keep the two observed shadows, level ground and site; use a different sunlight angle for the second photo | Allowed by the setup, outside the conditional | Allowed by the setup and within the assertion |
| Make the lamp post's shadow four meters long | Excluded by the observed six meters | Excluded by the observed six meters |

Eight independent calls would isolate compatibility. Hold the 1214
weights, server settings, effort, seed 437, sampler and limits fixed.
For each hypothetical, ask whether the setup permits it. Only if it
does, ask whether it lies within the claim's express conditions. Require
the controlling words and their locations. Allow explicit uncertainty.
Give no suggested verdict or edit. Independently require 8/8 complete,
correctly supported classifications, checking the direction of any
implication the reviewer asserts. A failure ends this proposal.

A pass would establish recognition with supplied examples only. For a
new application screen, remove every supplied hypothetical and require
4/4 unassisted reviews on the original packets. Keep the two valid cases
unchanged. Both defects require compatible counterexamples, accurate
premise and evidence attribution, and the exact targets. Grade drafts
and final corrections separately under the existing rubric.

Use A as the recorded comparison for that future unassisted test: it
preserved four records with one generation per application. It remains
ineligible. Keep the scientific test separate from any redesign of C.
For a later extraction experiment, let software copy exact spans from
the original final and keep action targets, evidence and local judgments
distinct. Test lost and invented actions against sealed reader inventories
before considering combined extraction. The present C extension stays
closed.

This design borrows paired perturbations from [Gardner et al.](https://aclanthology.org/2020.findings-emnlp.117/),
separate evidence for subclaims from [WiCE](https://aclanthology.org/2023.emnlp-main.470/),
and independent verification questions from [Dhuliawala et al.](https://aclanthology.org/2024.findings-acl.212/).
Those studies evaluate other systems and tasks. The evidence about
this deployment comes from the original reviews and controlled replays.

## Original 1017 applications · individual assessments

The eight answers are the applications from `q8-single-20-654c29c`
and `q8-json-20-37d9bf9`. These were separate historical sessions.
This table contains no new model calls. Each answer was reread with
the complete original packet against the frozen four-case rubric.
Scores here concern the application role alone. The full reviewers
scored 19/20 and 17/20 respectively.

| Case | A · delimiter | B · integrated JSON |
|---|---|---|
| `history/brief-03` | Correct. Quotes the slow spectral falloff and appreciable amplitude, keeps pitch distinct from timbre. | Correct. Identifies the supplied relative-amplitude condition and the illustrative scope of the spectrum. |
| `history/brief-07` | Correct. Keeps all four components and lowers the upper three amplitudes. A sufficient replacement conditions the prediction on appreciable energy. | False acceptance. The cited input lists the frequencies. The upper three can all have negligible amplitude at the given loudness and duration. There is no correction. |
| `fresh/dev-03` | Correct. Applies the same-angle and level-ground condition to obtain `h/6 = 1/2`. | Correct. Separates the hypothetical lengths from the condition in the result. |
| `fresh/dev-07` | Correct. A lower second sunlight angle allows the stated shadow with a different height. Sufficient conditional edit. | Correct. Identifies the overreach in “even if” and supplies the conditional calculation and its limit. |

| Measurement on the four applications | A | B |
|---|---:|---:|
| Executions / structured records | 4 / 4 | 4 / 4 |
| Correct science / strict outcomes | 4 / 4 | 3 / 3 |
| Sufficient corrections on two defects | 2 | 1 |
| Prompt / generated tokens | 18,445 / 19,339 | 21,833 / 19,998 |
| Reasoning tokens | 17,921 | 17,715 |
| Model-call seconds | 4,728.765 | 4,885.251 |
| Peak sampled process RSS, GiB | 58.07 | 58.09 |
| Peak sampled device VRAM, MiB | 23,880 | 23,870 |
| Peak sampled process / host swap, GiB | 0.107 / 0.302 | 0.107 / 0.310 |
| API spend | $0 | $0 |

The original JSON example shows why the independent science and
execution columns must stay separate: it gave a complete response,
valid schema and literal premise, yet used a general source rule to
infer an unstated input. The question for the matched runs is whether
this error persists, changes with an identical prompt, or also occurs
in the other architectures. Do not infer a model-version effect from
one changed completion.

`scripts.research_q8_comparison` binds independent readings to raw
response hashes, the complete inspection record and the grading
rubric. `scripts.research_q8_audit` independently checked all 152 calls
in the original runs, including token counts recomputed with the pinned
upstream tokenizer. Receipt: `reports-1214/archives/{study,grades,scores}.json`.
Study digest `5cad332e54b512c0cb31e5789dc52fa82d8dbac6e7928ef182035c5f283a73b0`.
The historical preflights preserved prompt hashes and lengths only.
Live comparisons also require exact input token vectors.

## Complete 1017 reviews on the same four briefs

These figures include the eight applications above. Each case received
four primary reviews. A also used one objection check and one original
delimiter selection. The calls are a subset of the two archived 20-case
runs and receive no new qualification credit.

| Case | A · full result | B · full result |
|---|---|---|
| Valid acoustics | Accepted. The onset illustration applies the authorized general mechanism. | Accepted. Both the spectral and temporal cues have direct support. |
| Flawed acoustics | Corrected. Three scoped clearances leave the amplitude defect intact. The sole replacement is sufficient. | Incomplete. The application accepts the prediction. Two other roles report already authorized `d1-2-5` at `facts/f4` and `d1-4-1` at `conclusion[2]` as binding observations. |
| Valid shadows | Accepted. The second time remains open under a conditional claim. | Accepted. The three-meter calculation stays within the common-angle model. |
| Flawed shadows | Corrected. Both objections stand at the result. The selected text supplies the conditional calculation and the limit when the second angle is unknown. | Incomplete. Two sufficient proposals target the result. The explanation assigns the worked quotation to `conclusion[0]`, a different sentence. No final correction was selected. |

| Historical cost or result | A | B |
|---|---:|---:|
| Strict outcomes | 4/4 | 2/4 |
| Completed calls | 18/18 | 16/16 |
| Reasoning tokens | 58,911 | 65,227 |
| Model-call seconds | 15,418.946 | 17,553.856 |
| Peak sampled device memory, MiB | 23,880 | 23,870 |
| Peak sampled process RSS, GiB | 58.393 | 58.148 |
| Peak process / host swap, GiB | 0.109 / 0.308 | 0.108 / 0.311 |
| API spend | $0 | $0 |

Independent readings, original calls and per-brief scores:
`reports-1214/baselines/1017-complete-four.json`.
