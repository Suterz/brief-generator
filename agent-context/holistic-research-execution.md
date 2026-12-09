# Whole-brief reviewer research: frozen execution record

This branch adds a research harness, not a production profile. The active
scoped workflow and native claim diagnostic retain their original
worktrees, configuration and GPU ownership. The local work in progress
in `briefgen/runtime.py` is excluded from this research commit.

## Benchmark custody and rubric

`benchmarks/holistic-commitments.json` commits 40 development briefs and
60 holdout briefs before holistic scoring. Each split is balanced by
pair and includes one citation-only defect. Development and holdout
have separate source cards and scenarios. Each case has a complete
question, evidence-backed fact, explanatory step and conclusion; these
are compact synthetic educational cases, while the original 35 measure
longer production briefs. Source cards are authored or synthetic records,
never represented as quotations from an external experiment or authority.

Labels and minimal corrections were checked against these frozen source
cards before candidate output. This is reference adjudication independent
of candidate outputs, not a claim that a separate human wrote or graded
the cards. The author necessarily knew the templates. The randomly
identified holdout packets and key are kept in private custody outside
development, have not been sent to any model, and must not inform tuning.
The original sealed workflow controls are untouched.

`research_benchmark.py` verifies mechanically bound source snapshots,
keeps the citation-only pair's wording identical, and commits the
packet and grading key separately. `score_holistic_research.py` binds
each independent grade to the raw response and reports material misses,
false positives, precision, recall and valid acceptance separately.

## Trial and promotion branches

Once the frozen native claim capture completes, grade it against
`semantic-capability-protocol.md`. The whole-brief probe changes the
amount and presentation of context while keeping native reasoning and
free-form answers. Its initial ten historical inputs are not evidence
of generalization. Use the same packets for Qwen/GPT-OSS if the whole
brief trial justifies a comparison, with their verified native settings
and separately reported context, offload and template differences.
Measure the complete rendered prompt; this harness refuses a request
that would leave insufficient room for the planned completion. A normal
termination is necessary, not sufficient evidence of semantic correctness.

Do not open the new holdout if no viable candidate survives development
and the historical 35. No holdout tuning, archived score overwrites,
model installs, production reintegration or media generation are
authorized by the research runner. Publish the comparative report and
wait for approval before production changes.
