# Astra complete-brief reference research

**Decision: freeze the simplest complete-brief instruction as the
provisional Astra reference.** It corrected both original false
rejections while preserving the defects in their matched flawed
briefs. The wider checks did not qualify it. The explicit
contextual-reading intervention did not improve the historical
decisions and verified reasoning on fewer fresh cases. The exact
installed DeepSeek replay is the next comparison.

## Controlled follow-up: `openai-reading-8385e0a`

| Arm and split | API completed | Verified reasoning | Correct dispositions | Valid accepts | Material found |
|---|---:|---:|---:|---:|---:|
| Exact repeat, historical | 4/4 | 4/4 | 2/4 | 0/2 | 2/2 |
| Contextual reading, historical | 4/4 | 4/4 | 2/4 | 0/2 | 2/2 |
| Exact instruction, fresh development | 8/8 | 4/8 | 4/8 | 3/4 | 1/4 |
| Contextual reading, fresh development | 8/8 | 2/8 | 2/8 | 1/4 | 1/4 |

There were no citation-only controls in this particular follow-up,
no unsafe accepts and no explicit withholds. Both arms made both
historical false-rejection calls under the frozen benchmark. All
verified required corrections addressed the designated defect. The
exact arm reproduced the four historical dispositions (4/4 agreement
on 05 and 16); stable classification includes repeating both errors.
It removed 16's unsupported printing order in the flawed case
without also demanding the one-color qualification there, while
demanding it on the valid twin. The contextual-reading arm found
both in the flawed case. On 05 the adapted arm articulated the
right lesson and still blocked on “alone.” On 16 it gave the
correct registration lesson and also inferred a one-to-one rule at
the detailed process level. These traces provide concrete evidence
about what the response judged; the tutoring critiques alone could
not establish it.

All ten nonverified calls completed with zero reported reasoning
tokens. Their answers were directionally correct on inspection but
are not counted. Actual usage matched preflight counts for all 24
calls (1,077–5,117 tokens); no context truncation or output cap.
Estimated generation: $0.265370 exact, $0.450378 contextual, for
$0.715748 total. Across both additional research batches, estimated
generation was **$1.981650**, with no ambiguous submissions and a
conservative cumulative reservation of **$38.631560** including
input-count and full output bounds. This excludes prior, separately
authorized R1 and scope runs.

Stop paid experimentation here: the most informative remaining
issue is the local stack's ability to complete and match the
whole-brief judgment. Further prompt variations on the same two
historical disagreements would not give independent validation.
For 05, a prospective evidence-layer experiment could bind the
actual acoustic-control methods; for 16, an independently adjudicated
typical-vs-universal process pair would test the observed ambiguity.
Neither can turn the current archived positives into wins or replace
sealed qualification. [VeriScore](https://aclanthology.org/2024.findings-emnlp.552/)
also found factual evaluation performance differed by text task and
fact density. The success on compact controls should therefore not
be treated as evidence of reliability on production-length briefs.

`reference-decision.json` pins the selected requests and grading
key by hash in XPS `qualification-receipts/openai-baseline-98320cd/`.
The matched local comparison uses both original 01 and 28 variants
from that exact reference. Its purpose is to measure the stack gap;
it cannot assign causality to quantization.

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
