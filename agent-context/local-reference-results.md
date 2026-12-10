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
