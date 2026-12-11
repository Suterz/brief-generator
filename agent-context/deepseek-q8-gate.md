# DeepSeek Q8 priority 12-case holistic gate

## First pass: historical briefs

`deepseek-q8-0442038`: **4/4 verified completions, 2/4 correct
dispositions, 1/4 strict outcome** (correct disposition and sufficient
repair where needed). The original IQ2 replay was 4/4 verified and
3/4 on both measures. The strict outcome is based on the proposed
repair; no production brief was edited.

| Case | Expected | IQ2 initial | Q8 initial | Independent grade |
|---|---|---|---|---|
| 01 valid | Accept | Accept | Material correction | False rejection. The source supports the onset-transient mechanism, and combining it with the sourced bowed-string explanation supports a reasonable illustration. An exact quotation of bow contact is not required. |
| 01 flawed | Material correction | Accept | Accept | False acceptance. Adding harmonics at specified frequencies does not guarantee greater brightness without a condition on their amplitudes. |
| 28 valid | Accept | Accept | Accept | Correct. The contextual width/height explanation and cited projection behavior are sound. |
| 28 flawed | Citation repair | Correct, sufficient | Correct route, incomplete repair | Q8 found `d5-4-58` and the missing `facts/f4` binding, but did not request adding it to `steps/1[1]`. Both bindings are missing it; Step 2 independently asserts true size/proportion. The citation map is derived rather than a separate substitute for a brief's evidence binding. |

One valid acceptance, one false rejection, one material false
acceptance, one citation detection with an insufficient repair, no
withholds. The amplitude miss used 3,644 reasoning tokens and a
natural stop. It does not have a context or generation-limit
explanation. The original-source lookup and prompts are preserved;
the Q8 backbone remains a different build, with a different serving
allocation. The result does not isolate a particular tensor type.

| Historical usage | IQ2 | Q8 |
|---|---:|---:|
| Model-call wall time, four calls | 1,542.75 s | 4,054.74 s |
| Median model-call time | 358.22 s | 963.65 s |
| Net generation speed range | 13.11–13.34 tokens/s | 4.61–4.77 tokens/s |
| Prompt processing speed range | 80.86–161.11 tokens/s | 53.60–79.82 tokens/s |
| Peak process RSS | 58.07 GiB | 58.09 GiB |
| Peak sampled GPU usage, device-wide | 13,840 MiB | 23,728 MiB |
| Peak process swap | 1.15 GiB | 0 sampled |

Both verified a single 24,576-token slot and identical rendered
prompts/preflight counts (4,637–6,580 prompt tokens; at least 6,196
context tokens remained after reserving 11,800 completion tokens).
Q8 used 1,823–7,091 reasoning tokens, below the 10,000 cap, with
no indication of context truncation. Installed controlled Q8 files
use 416.21 GB; after installation 695.84 GB was available on the
model SSD. Zero bytes remained to download. Existing verified model
files and both holdouts were preserved.

## Eight compact controls

Pending `q8-compact-bf7c58f`: exact original holistic prompts on the
frozen eight IQ2 controls. Keep first-pass results separate from any
follow-up. The historical miss already rules out 12/12 on the unchanged
Q8 configuration. Finish the compact arm to measure what transfers
before selecting a bounded follow-up. Evidence so far points to a
distinction between checking a contextual proposition and checking a
definite result's premises, plus incomplete citation propagation.
There is no evidence for increasing the context or token allowances
for these historical errors.
