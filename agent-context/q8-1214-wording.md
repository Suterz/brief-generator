# Acoustic wording comparison · 23 December 2026

## Result · 19:13 UTC · stop after the first comparison

**Original 1/2, clarified 1/2.** Replacing “harmonic-rich” with “other
sustained” did not recover the objection. Both reviews of 03 correctly
used the explicit strengths. Both reviews of 07 left findings and
unresolved empty. Four faithful records. No correction text, unnecessary
edits or secondary errors. No writer target. The error can occur without
the label; its contribution in other settings remains uncertain.

| Trial at `a835f80`, valid then flawed | Reasoning tokens | Model s | Session s | Scores |
|---|---:|---:|---:|---|
| `q8-1214-wording-original-437-a835f80` | 480 + 1,142 | 633.004 | 671.297 | `077d5738…` |
| `q8-1214-wording-clarified-437-a835f80` | 413 + 3,416 | 1,146.538 | 1,185.487 | `a7a86b39…` |

* First failure 18:46:09–18:52:23 UTC (`b5a3c8f4…`). Both original
  requests, input vectors, reasoning and finals matched the first two
  ordered qualification calls exactly, with distinct transactions and
  no cache hits. Prior direct applications on the original acoustic
  wording: seven valid acceptances, four sufficient corrections in nine
  flawed reviews across settings. Retain their separate grades.
* Clarified failure 18:57:57–19:12:59 UTC (`488c95f5…`). Only positions
  2040–2041 on 03 and 1995–1996 on 07 changed, zero-based. The valid
  answer explicitly identifies the amplitude dependency. The flawed
  answer says “No missing premise changes the taught result.” Its appeal
  to the real-instrument disclaimer cannot supply the upper strengths in
  the hypothetical. The trace considered imperceptibly weak components
  and the broader lesson. The final still treated added upper energy
  as establishing the audible contrast. The A4 and transfer readings
  stand. Same outcome after 2,274 more reasoning tokens.
* Both hosts passed 279 tests and reproduced the 375-request preflight
  `0ca2a855…`, the original and clarified studies `7d9c3525…` and
  `7f735525…`, and editions 14 and 15. `reports-1214/baselines/wording_results.py`
  reproduced `1214-wording-results-a835f80.json` (`16e7d407…`, file
  `3a9617c4…`). Original pages and grades unchanged. Matched 113 files
  (`d7208fb3…`), including 58 worker files and both complete editions.
  See `reports-1214/2026-12-23-wording.md` (`b22a9cfc…`),
  `edition-15/index.md` and `edition-15/execution.json` (`36dcdec8…`).
* Four uncached natural stops, 29,006 prompt, 6,237 generated including
  5,451 reasoning, 1,779.542 model seconds, 1,856.784 session seconds,
  zero retries, truncations, token differences, log issues or API cost.
  Peak RSS 56.8633 GiB, VRAM 23,692 MiB, process / host swap 0.1411 /
  0.3420 GiB; startup process swap 0.1583 GiB. Both workers exited 0.
  Locks free, nine shard stamps unchanged. Edition 15: 88 verified calls
  including eight postboot 1017, 406,905 prompt, 168,584 generated,
  141,485 reasoning and 43,518.445 model seconds.

The graded sequence refused both 1437 trials on both hosts. Four of
eight potential calls used. Close the wording experiment. No adopted
copy, resampling or fresh qualification. The 3/4 ordered application
gate remains closed under its own implementation. Return to planning
on how to judge a consequential prediction when the broad lesson still
holds. The separate overcorrection of shadow limits remains unresolved.
Keep both holdouts sealed and the downstream checkpoint in place.

## Authoring guidance to consider at the integration checkpoint

`briefgen/semantic.py` already uses `skills/synthesize/web.md` to ask
for a setup, a prediction, the reasoning and its limits. One short
check at that step could prevent a name from supplying a new premise:

> Name the items in a comparison using only what the setup establishes.
> Try reading the prediction with neutral names, keeping any explicit
> conditions. If a decisive property disappears, give its source, state
> it as an input to the hypothetical, or make the prediction conditional.
> Where several outcomes remain possible, say what the missing input
> can change. Keep definite results supported by the teaching model.

For instance, an example that gives pigment masses alone should refer
to “the blue mixture.” Calling it “the more concentrated mixture”
already settles the question. With equal final volumes, 6 g gives a
greater concentration than 4 g. With 200 mL and 100 mL respectively,
the comparison reverses (0.03 vs 0.04 g/mL). An explicit equal-volume
condition in the answer is sufficient for the conditional conclusion.

Offline on the matched 20, substituting **only** the valid conclusion
or result into each defective packet restored the entire valid packet
for gallery lighting, bead counts, pigment, pendulums and shadows. All
five use a decisive condition in the answer. Keep such conditions and
ordinary simplifications at the level of the lesson. For new synthetic
pairs, check that the setup permits an alternative on the defective
side and that the valid condition excludes it. Keep names neutral on
both sides before freezing the key. This suggestion has not been tested
on generated briefs. No production instruction was changed.

## Prospective decision, before generation

**Prediction.** If the label in the predicted result supplies the missing
strength to the reviewer, neutral naming will restore just the missing
correction on both previously failing requests. Both positive controls
must remain clear. Require two matched reversals before adopting a
clarification. This is a small test of sensitivity in known failure
conditions. It cannot identify a unique internal cause or estimate
reliability on new material.

**What is being tested.** The latest first failure was the 17:36:38 UTC
application in `q8-1214-ordered-applications-273bd90`. The added
frequencies were said to make the tone “richer and brighter”. Its
empty findings faithfully preserved the mistake. The same 7,223-token
prompt yielded a sufficient correction in the earlier ordering trial
with a different seed, server and position. Four of nine direct reviews
on the flawed wording corrected it. All seven valid controls passed.
These include deliberate interventions; keep the individual results.

The actual policy already prohibits supplying an input from the outcome
or a source rule. The traces show several routes to the same clearance.
On reversal the reviewer considered weak components, then assumed
meaningful audibility and discounted the narrower outcome. In the
materiality trial the label suggested substantial components. In the
ordered failure the reviewer also relied on any increase in high-frequency
energy. Successful reviews considered much the same relationships but
retained the weak case and treated the specified quality as a prediction
in its own right. The shortest clearance went directly to approval.
Grade only the finals. If the neutral copy still fails, inspect whether
the reviewer equates presence with a perceptible effect, imports a
typical example, or accepts the broader lesson in place of the prediction.
If an original control recovers, ordinary variation remains a competing
explanation.

### Intervention and scientific controls

Keep both originals in their archives. On the two unscored copies only,
change `example/result[1]` characters `[47:60]` from `harmonic-rich` to
`other sustained`. Both tones are already sustained. This preserves the
identity of the second tone, the definite prediction and all token
positions. “Second” alone would shorten the prompt. Exact original and
copy digests are in `scripts/research_q8_wording.py`.

* Valid: “The sinusoidal tone sounds soft and round; the other sustained
  tone, with appreciable higher-harmonic amplitudes falling off slowly,
  sounds brighter/buzzier.” The independent amplitude assumption and
  dependency in the limits stay in place.
* Flawed: “The sinusoidal tone sounds soft and round; the other sustained
  tone sounds brighter/buzzier.” Only frequencies are given, with common
  pitch, duration and loudness. With each upper amplitude ε times the
  fundamental, the upper energy fraction over whole cycles is
  3ε²/(1+3ε²). It can approach zero with all four components present,
  even after overall gain adjustment. A perceptible contrast is open.
  `d1-2-5` relates brightness to upper energy; `d1-3-1` allows a change
  in quality. Neither stipulates this example's spectrum. Require
  a compatible contrast and a sufficient conditional or possibility at
  that result alone. Preserve A4 and the `d1-4-1` transfer. No numeric
  threshold, real-instrument observation or universal rolloff requirement.

The full source briefs differ at assumptions[1], result[1] and limits[1].
Keep the original request, assignment, objectives, facts, prerequisite
links, arithmetic, citation map, retained excerpts, other words and
grade inventory. No labels, paired examples, hints, grades, previous
answers or extra evidence enter a request. No serving-time substitution.
`baselines/wording_preflight.py` verified 375 prospective primaries:
42 change two adjacent tokens each, 333 stay identical against their
same-presentation controls, 1,168 minimum reserve. All 13 earlier graded
reports reproduce. The direct rubric remains `2504a702…`.

### Run order, promotion and stop

New allowance: **at most eight** local applications, no retries or
writers. Use `scripts.research_q8_targeted --trial` in this order,
passing all independently graded `--previous` names. Start a fresh
one-slot Tandem v0.5.2 server per row, same native 1214 Q8_0, automatic
expert sharing, 24,576 context, 12,000 reasoning, 13,800 completion,
effort 50, temperature 1, unchanged samplers and B-direct/1 JSON.
Identical case positions within each block. Each row costs 14,503
prompt tokens. Four rows at the previous median pair duration would
take about 55 model minutes. No API expenditure.

| Trial | Presentation | Order |
|---|---|---|
| `wording-original-437` | Scenario before result | 03, 07 |
| `wording-clarified-437` | Scenario before result | 03, 07 |
| `wording-clarified-1437` | Original field order | 07, 03 |
| `wording-original-1437` | Original field order | 07, 03 |

Evaluate each same-seed comparison separately. At 1437 use only the
acoustic applications, in their relative reversal order. Both runs in
that block omit the preceding shadow calls. Preserve every first attempt.
Require verified natural stops, uncached complete reasoning, exact
request bytes, token counts, log and memory accounting, and independently
grade the submitted judgments, evidence, premises, pedagogy, recordings,
targets and drafts under [the direct rubric](q8-1214-direct-rubric.md).
Reconstruct the worker results before scoring, mirror and replay on both
hosts. Compare each condition with its named archived reference. Retain
the original and clarified scores separately. Require an actual faithful
false acceptance of 07 on each original and two strict passes on each
copy, including the sufficient sole correction. A valid 03 must pass in
every run. Stop after the first failed or inconclusive block or unresolved
execution failure. Do not try synonyms, resample or alter the original
qualification. Record each study and a consolidated decision.

Only on both contrasts, freeze a separate benchmark revision using
the two clarified copies consistently by message identity, including
historical aliases 05 and 26. Retain the scenario-first presentation
for all qualification primaries: it is the latest failed reference and
also preserved the shadow illustration in its matched factual diagnostic.
Keep the same four responsibilities, `write_single=False`, no application
skip unless both example and transfer are absent, and unchanged grading
keys. Writers see the complete effective brief and only distinct proposals
for a verified target. A missing finding cannot be delegated. Test a
dedicated writer for a necessary insufficient sole proposal only under
the agreed separate intervention.

Start fresh with no diagnostic credit. Advance automatically on independently
replayed perfect stages: applications 4 → full four 16 → reversed four 16
→ matched 20 (66) → development 40 (120) → historical 35 (119) → independent
core 10 (34). Use 437 except 1437 for reversed four and core. Preserve
valid shadow and pendulum conditionals, independently test their overclaims
and reject unnecessary illustration edits. Require fresh acceptance of
each isolated historical/core topic 28 attachment copy. Retain the topic
15 discrepancy and pause if it alone remains. Recheck earlier gates on
consequential changes. Stop progression on any failed gate. Return to
planning after two failed interventions on one problem. Keep all weights,
receipts and previous grades; keep both holdouts sealed. No production
integration, three-ticket repair qualification, saved-brief cohort,
narration qualification or media work.
