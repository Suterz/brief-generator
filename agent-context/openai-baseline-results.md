# Astra complete-brief reference research

The complete-brief instruction corrected both original false
rejections while preserving the defects in their matched flawed
briefs. It did not qualify on the wider panel. The main remaining
question is whether a contextual learner reading improves the
materiality decision without losing decisive corrections.

## First pass: `openai-baseline-98320cd`

These are independent checks against the frozen judgments and original
sources, with the candidate's own self-evaluations excluded.

| Panel | API completions | Verified native reasoning | Correct dispositions | Valid accepts | Required material found | Citation-only routed |
|---|---:|---:|---:|---:|---:|---:|
| Historical | 10/10 | 10/10 | 8/10 | 3/5 | 4/4 | 1/1 |
| Development | 16/16 | 7/16 | 7/16 | 5/8 | 1/7 | 1/1 |

There were zero unsafe accepts and zero explicit withholds on the
verified calls. Two historical positives received material corrections
against the frozen labels. Nine development completions (three
positives, six material defects) returned zero reasoning tokens;
their answers were directionally correct on inspection but are not
verified results. All reported input counts matched preflight exactly
(1,089–8,055 across both scored and diagnostic submissions). No output
limit or context truncation occurred using the frozen 16,384 output
limit and disabled truncation.

- **01:** the valid brief's harmonics and attack explanations now pass.
  The flawed hypothetical needs a condition on the added harmonics'
  audibility; the proposed condition fixes the actual prediction.
- **02:** the flawed explanation compares maximum bending stress while
  holding the moment rather than both the moment and the cross-section
  position fixed. The proposed replacement uses sag at matched load,
  corrects the stiffness/failure-load inference, and removes the
  directional ambiguity in the transfer.
- **05:** the flawed version wrongly attributes the 2007 data for a
  single test seal to multiple seals. Astra found the issue and located
  the affected fact, step and conclusion. Both versions also say
  “hydrodynamic information alone” with `d1-1-2`. That abstract states
  blindfolded trail following using whiskers; it does not give the
  acoustic control. The conclusion already bounds the lesson to the
  experimental condition and distinguishes it from how wild seals hunt.
  The [authors' research group](https://www.marine-science-center.de/en/the-research-groups/ag-g-dehnhardt/research)
  describes acoustic masking during trail production and engine-off
  tracking, supporting the lesson but outside the frozen packet. This
  is an evidence-coverage/precision disagreement, not evidence that
  the validator should suppress support concerns or that the phenomenon
  is false. The new source is diagnostic only and was not used to
  change the benchmark score or packet.
- **16:** Astra correctly removed the flawed conclusion's “keyblock
  outline first” sequence, which `d3-1-8` does not establish, and kept
  the successive impressions and registration mechanism. It also
  objected to the one-color-per-block wording in both variants.
  `d3-1-3` itself presents separate blocks as the normal process and
  documents a two-color exception. Reading the brief as a typical
  workflow supports the frozen accepted label; reading the repeated
  “each” and “one” literally supports Astra's objection. Record the
  benchmark disagreement and real scope ambiguity without relabeling
  the case or turning acceptance into a prompt requirement.
- **28:** Astra leaves the valid projection explanation alone and
  correctly adds `d5-4-58` to the flawed fact and dependent step without
  rewriting the explanation or removing the adjacent `d5-4-57`.

All four verified historical material findings included a sufficient
fix for the designated defect. The verified development correction
restored the squared-speed relation. The development citation response
identified the exact `s2` binding at both locations and preserved prose;
unlike the historical case, it proposed replacing the nondecisive
`s1` rather than retaining it. These are research proposals, not
applied repairs or verified downstream outcomes.

Both answer-informed diagnoses completed with reasoning. They identify
two competing possibilities: a model can read the claim too broadly,
or read it correctly but impose a blocking precision requirement. Their
suggested paraphrase check motivated the controlled follow-up; their
descriptions are not causal evidence or accuracy measurements.

Estimated Standard generation: $1.043204 for 26 reviews and $0.222698
for two critiques ($1.265902 total). No transport ambiguity. The first
launcher (`86848a9`) failed in offline key assembly before the first API
call. The successful run originally reserved $19.045660; the cumulative
ledger subsequently raised that run's reserve to include the extended
cache-write rate. Input-count billing is bounded by the ledger and is
not included in the generation estimate.

Raw records: XPS `qualification-receipts/openai-baseline-98320cd/`.
The earlier `openai-r1-a3001d1` and `openai-scope-54077b9` reports
and scores remain separate. Neither private holdout was opened.
