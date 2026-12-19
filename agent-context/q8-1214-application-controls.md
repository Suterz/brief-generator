# Application controls for the 1214 migration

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
