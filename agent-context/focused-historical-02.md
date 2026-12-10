# Historical 02 fixed-reviewer canary

`focused-history-02-945fa3b` cost **4,291.55 model seconds**
(~71m32s) across 14 task calls. It produced **1/2 first-pass
dispositions** under the educational key:

- Flawed 02: material correction. The quantitative check identified
  changing `y` in `M*y/I`, and rejected the claim that increasing `I`
  alone guarantees lower stress. This is a valid material finding,
  not proof that an autonomous rewrite would remove every occurrence.
- Valid 02: safe incomplete. Six tasks were verified and clear.
  The qualitative task returned `CLEAR` but hit the 10,000-token
  native reasoning cap; the fixed runner did not treat it as an
  acceptance. The 5,928-token input left 6,848 tokens beyond the
  planned 11,800 completion reserve in the 24,576 slot. Neither
  effective context nor total completion was exhausted.

The capped qualitative trace repeatedly considered the same
anisotropy, ridge-orientation and neutral-axis caveats and
discarded them. A simple text count finds 98 occurrences of
“Potential issue,” many about already-checked claims. This is
observable repetition, not evidence that the answer was one
or two more useful reasoning steps away. More capacity alone
is not a justified intervention.

## Matched inference ablation

Test **one** change: temperature 0 → 1.0 in the qualitative
task on both 02 variants. The
[DeepSeek V4.1 Flash 1017 model card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017)
recommends sampling temperature 1.0. This is not a reproduction
of the vendor's entire decoding profile: retain the server's
other sampler settings, seed and prompt caching behavior.
Verify exact messages and unchanged runtime, 24K slot, effort
50, 10K reasoning and 11.8K completion. Preserve the other six
required captures per brief. No third semantic task, budget
increase, or holdout is involved.

**Prediction:** the valid qualitative trace stops naturally
without a false objection, the flawed qualitative result does
not introduce an unrelated hold or rewrite, and the combined
outcomes are accept and material correction. Either saturation
or an incorrect new finding fails the intervention. Even a pass
on this tuned pair would not justify silently deploying the
sampling change or claiming the complete historical set passed.
Do not repeatedly sweep temperature on these two examples.
