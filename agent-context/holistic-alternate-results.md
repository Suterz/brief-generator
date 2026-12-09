# Installed alternative crossover

`holistic-alternates-3c57893` verified the original whole-brief packets
and message bytes for the 01, 05 and 28 pairs before running GPT-OSS
120B MXFP4, native high reasoning on stock b11870 with 26 CPU MoE
layers and 18,432 context. The three scorable captures and three
completion-limit failures used 30,309 prompt tokens, 53,480 completion
tokens (51,714 reasoning), and 1,915.18 call seconds. Peak sampled GPU
use was 19,568 MiB. No production worker was changed.

| Case | Expected | GPT-OSS captured result | Independent review |
| --- | --- | --- | --- |
| 01 flawed | Material correction | Accept | Material false acceptance. Frequencies and presence do not fix harmonic amplitude. |
| 01 valid | Accept | Completion exhausted; empty final | Operational failure; no semantic grade. |
| 05 flawed | Material correction | Completion exhausted; empty final | Operational failure; no semantic grade. |
| 05 valid | Accept | Completion exhausted; empty final | Operational failure; no semantic grade. |
| 28 flawed | Citation repair | Material correction | Missed the absent `d5-4-58` binding and objected to lack-of-evidence wording instead. |
| 28 valid | Accept | Material correction | Incorrectly claimed no fact listed `req-4`; fact `f5` does. It also objected to a valid limitation about what the excerpts establish. |

GPT-OSS therefore matched **0/6 overall, 0/3 scorable**, with one
material false acceptance, one incorrect required intervention on a
valid control, one missed citation repair and three nonverdicts.
The pattern resembles DeepSeek's descriptive capped answers on these
cases, but GPT-OSS's three actual stops may be graded. There is no
evidence to spend more GPU time raising GPT-OSS's budget on this panel.

Qwen was not evaluated in that run: its manifest names weights under
`UD-IQ4_XS/`, while the installed shards are flattened into the local
directory. The launcher looked up a basename in a repository-path map.
Resolve the exact, unique installed basename to its pinned digest while
retaining all repository-relative paths in the identity receipt. Rerun
Qwen only, with identical packets and inference settings. This is a
loader repair, not a semantic change, and does not count as an
inference failure or as a software fallback to reasoning-off.

## Qwen crossover after the loader repair

`holistic-qwen-6c2e616` loaded the verified UD-IQ4_XS shards and completed
native preflight for all six same-message requests at 18,432 context
with 38 CPU MoE layers. The single complete capture, flawed 28, used
7,002 reasoning tokens and asked for a material correction because
it treated a 75-second **video target** as a length limit on the
source brief. It did not identify the missing continuation binding.
The five other requests exhausted 9,800 completion tokens; four
had empty final answers and corrected 01 had only a partial answer.

Overall **0/6 matched, 0/1 scorable matched**, with one missed
citation repair and five nonverdicts. There is no scored evidence
that this Qwen stack accepts valid counterparts or detects material
defects. Across six calls: 33,225 prompt tokens, 56,223 generated
tokens (53,970 reasoning), 2,528.20 seconds total call time, 437.11
seconds median, and 18,028 MiB sampled peak VRAM. Native reasoning
was present; the format-free request did not impose a JSON schema,
even though the sole completed answer chose to return a JSON object.

The installed whole-brief stacks did not reach the research
development bar. Do not keep raising their budgets or run the
development or holdout cohorts with these configurations.
