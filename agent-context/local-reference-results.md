# DeepSeek: matched replay of the provisional Astra reference

Installed DeepSeek IQ2_XS completed all four exact-message cases and
scored **3/4** against the frozen independent labels. Astra scored
4/4 on these same four packets. The local miss was a material false
acceptance, so this candidate cannot proceed to autonomous repair or
qualification.

| Topic | Frozen disposition | DeepSeek | Independent finding |
|---|---|---|---|
| 01 valid | Accept | Accept | Correctly left the conditional harmonic example and distinct attack cues intact. |
| 01 flawed | Material correction | **Accept** | Frequencies of added harmonics do not fix their audible amplitudes. The brief guarantees a brighter/buzzier tone anyway. |
| 28 valid | Accept | Accept | Correctly read the widths/heights lesson with the projection context. |
| 28 flawed | Citation repair | Citation repair | Named the missing `d5-4-58` on `facts/f4` and the corresponding Step 2 sentence, retaining `d5-4-57`; no wording change. |

Valid acceptance 2/2, material detection and sufficient correction
0/1, citation correctness 1/1, no false rejection or withhold. No
repair was applied. In the flawed 01 trace, the reviewer compared the
example to a source describing a buzzy sawtooth and another saying the
tone quality differs. It treated that as support for the specific
brightness prediction without checking whether the assumed amplitudes
justify it. “Hypothetical” addresses whether a recording was observed;
it does not supply the missing operand.

Native thinking was rendered at effort 50 and verified on 4/4
under an effective single 24,576-token slot, an 11,800-token total
completion reserve and a 10,000-token reasoning cap. Measured and
actual input counts matched exactly (4,637–6,580); at least 6,196
context tokens remained beyond the full completion reservation.
Reasoning ended naturally after 2,785–6,506 tokens. The flawed 01
response used 4,563 reasoning tokens. Neither input truncation nor
a generation cap explains the error. Total call time was 1,542.75s
(25m43s), plus 22.87s startup including weight verification; peak
RSS was about 58.1 GiB. This is a stack difference, not a
quantization result.

## Bounded next comparison

Keep the same runtime, native settings, weights and evidence. Run
the exact holistic instruction and a fixed prediction-premise check
on the full 01 pair and a different shuttle-throughput pair. The
shuttle pair is new to this matched local holistic setup; it comes
from the frozen development corpus previously used in focused
research, not either sealed holdout. The premise check sees all
brief fields and evidence, and explicitly tests whether the stated
inputs determine a prediction. Its output is limited to that task.

If the broad reviewer repeats the miss and the focused check finds
the omitted assumption without blocking either valid control, the
smallest next candidate is a holistic reviewer augmented only for
prediction premises. If an exact repeat alone recovers the defect,
measure variability and task lift separately. If the narrow check
also misses, the decomposed approach has not shown sufficient
transfer; hold downstream release and use the matched protocol for
a compatible precision/model comparison. No broad GPU sweep or
precision download follows automatically.

Local replay receipts: XPS `qualification-receipts/local-reference-626385c/`.

## Premise check result: `local-premises-e56a6c7`

Eight of eight calls completed with verified reasoning at the fixed
settings. At least 6,196 context tokens remained beyond the full
completion reservation; no reasoning or generation caps. Holistic
repeat plus transfer took 1,084.91s for four calls; the fixed premise
task took 939.41s for four calls. Reasoning counts ranged 185–6,423
and 817–4,812 respectively.

| Arm | Verified | Correct decisions within task | Sufficient material corrections | False accepts or clears | False positives |
|---|---:|---:|---:|---:|---:|
| Holistic | 4/4 | 2/4 | 0/2 | 1 | 1 |
| Premises only | 4/4 | 4/4 | 1/2 | 0 | 0 |

The holistic repeat again accepted the flawed acoustics brief and
changed the valid twin from ACCEPT to CITATION REPAIR (one of two
exact dispositions reproduced, the unsafe one). It asked to delete
a reasonable illustrative inference about bow contact or add a new
literal source, rather than identify a missing retained binding.
The targeted arm correctly fixed the missing harmonic amplitude,
and cleared the valid acoustics and shuttle cases. No call withheld.

Both arms diagnosed the flawed shuttle comparison: full shuttles
need not have equal capacity, and driving speed does not fix cycle
time. The holistic replacement still stated a false necessity that
higher driving speed must cause the trip-rate advantage; shuttles
with unequal capacity can have higher throughput even at a lower
trip rate. The scoped replacement still made an incorrect
“only when” assertion about capacities, loading and trips. A
sufficient general replacement compares the products (riders per
trip × trips per hour), or explicitly restricts the answer to
equal capacities and a higher completed trip rate without additional
necessity claims. No proposed edits were applied or tested.

The scoped task is a useful premise detector, with an unresolved
correction-quality issue. Adding it to the holistic pass could
catch the observed false acceptance, but it cannot rescue the
repeat's false citation rejection. Do not promote this union as a
qualified reviewer.

Run one available alternate stack before requesting weights: the
installed Qwen3.5-122B-A10B UD-IQ4_XS, stock runtime, exact same
four provisional-reference prompts. Its previous run with an older
semantic instruction and 9,800-token completion budget had 1/6
verifiable finals. Use an effective 24,576-token slot, native
reasoning and a 16,384-token total output budget; verify room for
every input before generation. Temperature is 1.0, as in the
matched DeepSeek replay. Compare completed verdicts, correction
sufficiency and resource use before interpreting any gap. Changes
in model, runtime and native budget remain clear confounders for a
precision claim.

## Installed Qwen alternate: `local-qwen-04f5de0`

**2/4 correct.** Both valid briefs passed. Qwen accepted the same
flawed acoustics example DeepSeek missed, and misrouted the projection
citation repair to a material claim about interior doorways. The
cited passages concern exterior faces, and the audience description
does not independently establish that the example is about an
interior doorway. The proposed wording does not fix the missing
binding. Material detection/sufficient correction 0/1, citation
repair 0/1, unsafe accepts 1, no false rejections of positives and no
withholds. The incorrect disposition on the citation-only negative
is a separate routing error.

All four answers completed with verified native reasoning
(3,805–7,678 reasoning tokens) and no caps. One accept is the
unexplained word `ACCEPT`; acceptance does not require a rewrite or an
unsolicited rationale in this protocol. Preflight and actual prompt
counts matched (5,081–7,197) and at least 995 context tokens remained
after reserving the full 16,384-token generation allowance. The
screen took 1,170.39s before 32.72s startup; peak GPU use was 18,176
MiB and process RSS 46.8 GiB. The improved completion relative to the
older run reflects changes to prompt/settings together; it does not
rescue semantic accuracy.

## Installed same-weight runtime comparison

Before making a purchase or proposing an IQ3 trial, compare the
acoustics pair under `stock-tandem-base` on the installed IQ2_XS
weights. Keep the verified expert routing, same source packets,
template rendering, 24,576 context, effort 50, temperature 1.0,
seed 437, 10,000 reasoning cap and 11,800 completion allowance.
Check exact rendered-prompt hash and preflight budget equality
before either call. Keep the existing serial GPU lease. A repeat
of the same miss would weigh against blaming the tandem engine
alone; a changed result motivates a bounded confirmation because
the tandem run itself established that a valid twin's disposition
can vary even at the same settings. A loading or preflight failure
is an operational compatibility result and does not establish a
semantic difference.

The first stock run (`local-stock-fd40a5b`) loaded and reproduced
both rendered prompt hashes and reservations. Neither request
returned a final: the 1,200s client deadline canceled them during
generation (about 2,300–2,400 tokens generated, with no indication
of context truncation). The runtime logged the first 100 generated
tokens about 12–13 minutes after each request began, and the flawed
case was decoding near 5 tokens/s at cancellation. This establishes
an operational throughput difference; there is no stock semantic
score yet. One fixed repeat increases only the client deadline to
4,200s, enough for about 13 minutes of prefill and 11,800 tokens
at a conservative 3.5 tokens/s. Keep both earlier timeout receipts.

The deadline-only repeat (`local-stock-8255724`) completed **2/2
verified; 0/2 correct**. It accepted the acoustics brief missing the
harmonic amplitude condition and rejected the valid twin's bow-contact
illustration as a citation defect. Those dispositions reproduce the
second tandem pass exactly, despite the runtime difference. The first
tandem pass accepted the valid twin and also missed the flaw. Across
three whole-brief DeepSeek passes on this pair, the same flawed input
was accepted all three times; the valid input passed once. Both
runtime answers ended naturally with 5,174 and 7,456 reasoning tokens,
identical rendered prompts and at least 6,196 extra context tokens
beyond the full generation reserve. No indication of truncation.

Stock used 3,920.10 model-call seconds (65m20s) plus 84.18s at startup;
the corresponding original tandem pair used 647.76s (10m48s).
Stock prefilled at 9.16–9.23 tokens/s and decoded at 5.16–5.23
tokens/s. Peak stock use was 13,052 MiB GPU and about 59.5 GiB RSS.
That is a significant operational difference. Swapping the runtime
did not correct the recurring semantic miss; it does not prove that
all future runtimes are equivalent or that quantization is the cause.

## Decision: pause for the next model authorization

No installed stack demonstrated reliable full-brief judgments and
sufficient corrections. Keep the one-call Astra policy as a
**provisional** comparison only. Preserve the scoped prediction task
as diagnostic evidence rather than a release component. Accurate
classification must be followed by verified correction: the historical
citation must be added at the named stable bindings, and any material
edit must remove the identified defect without introducing a new one.
Neither a changed brief nor a reviewer acceptance is success on its
own. Do not open the holdouts or start production reintegration on
these results.

The next practical live model comparison, subject to download approval,
is the pinned [Qwen3.8-27B Q8_0](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF/blob/4af51b3542f775b0a8e4b310bfb3f17e01c306c9/Qwen3.8-27B-Q8_0.gguf)
at **29.05 GB**, CPU/GPU offload on the existing host, and the same
complete-brief messages with native thinking. Prefer Q8 for the
accuracy-first screen; 19.87 GB Q5 is a lower-resource option, not
an established reviewer. This tests an alternative reviewer and
cannot assign causality to DeepSeek's quantization. A controlled
same-base DeepSeek IQ3 trial would require about 233.5 GB of new
backbone data plus space for a separate restamped Engram copy, with
load and performance uncertain. [Local reference plan](local-reference-plan.md)
records the observed metadata and hardware constraints. Higher-precision
inference remains untested. No model weights were downloaded, and there
were no production or hardware changes.

## Qwen3.8 Q8 serving diagnosis

`qwen38-q8-0442038` failed to load the verified ggml-org Q8 weights
with `b11870` (`blk.0.ssm_beta.weight` missing). The verified
`b13146` CUDA 12.8 release loaded the same artifact and confirmed one
24,576-token slot. `qwen38-q8-85d825a` reserved all 16,384 output
tokens, with at least 957 tokens extra context. Two stopped responses
had measurable reasoning but malformed, repetitive final text; they
pass capture checks but had no interpretable disposition. A third
stopped at one output token with no final or reasoning. The fourth
was canceled at the 1,200-second client limit. **Zero usable verdicts**;
no valid rejection or defect-detection score can be inferred. One
could extend the timeout, but that does not explain the malformed
short completions.

Use the same verified model, server, prompts and sampling on
short and multi-thousand-token arithmetic controls, comparing
38-layer GPU offload with CPU only. A coherent CPU answer but
malformed mixed answer would implicate the mixed backend path and
motivate an isolation test before another reviewer run. If both are
coherent on both lengths, investigate the exact review packet or
sampling. If both fail, a common weight/conversion/runtime issue
remains plausible. A [community quantization study](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF/discussions/135)
reports some long-reasoning regressions across engines with lower
precision, but results are mixed and do not diagnose these Q8
malformed outputs. Keep these controls out of semantic scores.

`qwen38-integrity-4e0b639`: all four controls returned the correct
calculation (317), at 93 and 6,465 rendered tokens. All captures
verified native reasoning, and the short final was identical in both
arms. Generation was 3.65–3.83 tokens/s with 38 GPU layers and
1.48–1.55 tokens/s CPU-only. This does not reproduce the bad reviewer
generation or isolate it to mixed offload. The canaries used greedy
sampling and short answers; the reviewer used temperature 1.0 and a
much larger allowance. If revisited, change only sampling on an
exact malformed historical request before drawing a hardware or
quantization conclusion. Defer further Qwen calls behind the priority
DeepSeek Q8 benchmark.
