# DeepSeek self-evaluation and blind transfer

The original DeepSeek IQ2 tandem whole-brief judgment (`brief-07`,
`local-reference-626385c`) accepted the acoustics example. Its scenario
fixes the frequencies of the extra harmonic components without fixing
their relative amplitudes, while the prediction declares a brighter or
buzzier tone. The original sources tie brightness to the strength of
high-frequency components. This miss repeated under both installed
DeepSeek runtimes. A narrowly scoped prediction check caught it, but
there was an insufficient correction on a different domain. Full review
and proposed edit quality are separate outcomes.

1. Reuse the archived original instructions, full user packet and
   model's exact final response. Ask for independent reconsideration
   without identifying the disputed premise. Require verified native
   reasoning, prompt preservation, a reserved completion allowance and
   natural completion. Save the final response before advancing.
2. Then disclose the amplitude issue and ask whether it invalidates
   the original verdict, whether specific instructions or prioritization
   may have mattered, and what testable intervention might generalize.
   Archive the second turn separately. Its explanations are hypotheses;
   its verdict will never count as independent detection or accuracy.
3. Freeze a competing explanation and one targeted check based on the
   evidence. Compare the original whole-brief policy with the new
   approach on fresh unrelated matched pairs, using new stateless calls.
   Freeze the key and verify the original evidence before sending either
   arm. Give both arms all context and record completion, material
   detection, valid acceptances, binding errors and independent
   correction sufficiency. Do not open either holdout.

Prediction: a reviewer that merely associates a conclusion with a
relevant excerpt may change its answer after the missing premise is
supplied, without finding the gap unaided. A useful intervention must
detect missing premises on new inputs without rejecting valid matched
premises. Recovery on the original unhinted case would demonstrate that
reconsideration can work once, not first-pass or transfer reliability.

The fresh development packet inventory is frozen at
`self-evaluation-transfer-v1-frozen`. Four pairs cover watercolor
concentration, reflected-light measurement, percentages with unequal
denominators, and a retained-but-unbound map-catalog excerpt. The
three quantitative negatives require a missing operand or an explicit
condition; the fourth is a routing control. The answer key is a
separate artifact. Packet hash:
`62a5e72661a3e6e933708d0328929054be08ada2be508b8b6bead3669e93ca52`.
These small authored cases are development diagnostics, not independent
production qualification.

## Staged result and transfer intervention

| Stage | Verified | Result |
|---|---|---|
| Original first pass | Yes | Wrong `ACCEPT`; the illustrative comparison was treated as sufficient. |
| Unhinted reconsideration | Yes | Wrong `ACCEPT` again. The reviewer located an issue about the precision of real instrument spectra and explained why it was optional; it did not test the missing amplitude in the explicit synthetic prediction. |
| After disclosure | Yes | `MATERIAL CORRECTION`; located the claim and correctly gave the amplitude/audibility condition or a conditional replacement. Non-scoring. |

All original conversation messages were retained by the rendering
preflight; actual counts matched the rendered counts exactly (6,687
and 7,126 tokens). Native effort was 50, with 2,959 and 1,576 measured
reasoning tokens, respectively. No cap or truncation. The two calls
took 526.98 seconds, excluding startup. Raw receipts:
`qualification-receipts/self-evaluation-a379253/panel/`.

The model suggested that treating the example as illustrative may have
made it confuse permission to simplify with sufficient conditions for
the example. The unhinted response's focus on realism is consistent with
that, but another explanation is broad-review attention: it answered the
overall lesson without checking the actual output of an example. The
same model earlier found the defect under a scoped check. Neither
observation proves a hidden cause or that the general educational policy
was wrong.

Generalize the model's domain-specific suggestion to one practical
change: require a short premise witness for definite predicted results
in the final answer, identifying what fixes the operands, or give a
counterexample that respects the brief. Compare against the exact
original system instruction on all eight frozen packets, with the same
reasoning effort, temperature, seed and token budgets. Never include
the self-evaluation or answer key in either arm. Predict that the extra
check will recover any missed missing-operand defects without raising
false rejections or altering citation-only routing. If both arms pass,
report no demonstrated lift. If detection gains come with inadequate
repairs or over-refusal, keep those outcomes distinct.

## Blind transfer result: `premise-transfer-a5b8abc`

| Arm | Verified | Correct dispositions | Valid accepted | Material detected | Sufficient material corrections | Citation repair |
|---|---:|---:|---:|---:|---:|---:|
| Original holistic | 8/8 | 8/8 | 4/4 | 3/3 | 3/3 | 1/1 |
| Holistic + premise witness | 8/8 | 8/8 | 4/4 | 3/3 | 3/3 | 1/1 |

No false accepts, false rejections, or withholds. Both arms named
the exact two locations and retained excerpt for the citation-only
repair. The three material corrections remove the unsupported
unconditional conclusions. Witness responses additionally supplied
valid counterexamples for the material cases. The witness explanation
on valid gallery lighting introduced “only if equal incident light”:
equal light is sufficient, but an unequal pair can still give the
white card a higher reading. The verdict correctly passed the original
brief; the new necessity claim is an explanatory error, not a false
rejection.

Actual prompt counts matched rendering on all 16 calls. No cap
or truncation. Reasoning ranges were 251–3,163 tokens (original)
and 457–3,264 (witness). Total model-call times were 787.27 and
927.00 seconds, before startup. The observed disposition gain is
zero on these compact controls. In particular, each synthetic
record made the missing variable conspicuous. The result establishes
blind transfer on this panel, not a causal improvement from
self-evaluation or reliability on the longer historical briefs.
Keep the simpler holistic prompt as the matched model baseline.

## Full-length challenge

Freeze the same premise-witness instruction without further tuning.
Reuse the original verified acoustics baseline rather than repeat a
third tandem miss; run the witness instruction on both acoustics
variants. Test both instructions on the full historical corrugation
pair, an already labeled different topic. The correct inference
distinguishes bending stiffness from failure load and does not hold
distance from the neutral axis fixed when the cross-section changes.
The valid case should still pass. Report proof quality and sufficiency
of proposed edits, preserve all completions and any limits, and treat
both historical pairs as challenge diagnostics distinct from the
fresh development result and from qualification.

### Result: `premise-history-ba6e6f7`

All six new captures completed with verified native reasoning. The
original prompt scored 1/2 on the corrugation pair; it left the valid
brief alone and accepted the flawed one. With the frozen premise
witness, both valid cases passed and both defective cases were accepted
(2/4). There were no material corrections, false rejections or
withholds. The original acoustic false acceptance is reused as the
matched comparison, not counted as a new call.

- **Acoustics:** the witness explicitly named the correct amplitude
  condition on the valid case. On the flawed case it listed a shared
  frequency, listed the extra frequencies and loudness, then falsely
  asserted that these fix brightness. The required witness is not
  independently checked by merely appearing in the final response.
- **Corrugation:** both instructions treated support for the general
  stiffness relationship as support for the brief's flawed separate
  stress comparison. The added witness answered the stiffness
  question without confronting the distance from the neutral axis
  in the asserted stress conclusion.

The two original corrugation calls took 862.84s; the four witness calls
took 1,859.92s. Reasoning counts were 2,405–7,412 (original) and
2,228–9,747 (witness). All ended below the 10K cap with matching
preflight token counts. The longest witness was near the cap but
terminated naturally; caps cannot explain both misses. The compact
8/8 tie did not show that the intervention solved the hard cases.
Retire this single-call amendment as an accuracy fix and keep the
original instructions frozen for the priority Q8 comparison.
