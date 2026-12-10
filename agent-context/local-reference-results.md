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
