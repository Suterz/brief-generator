# Native JSON Q8 — frozen 20-case benchmark

Run `q8-json-20-37d9bf9`; inference code `37d9bf9`. **17/20 strict,
not qualified.** The frozen delimiter reference was 19/20. The JSON
run recovered the pendulum repair and regressed on three other cases.
No repaired or replayed output is substituted for a first pass.

| Panel | Strict | Sufficient final repairs | Calls | Reasoning tokens | Model-call seconds |
|---|---:|---:|---:|---:|---:|
| Historical | 2/4 | 1/2 | 14 | 83,489 | 21,927.48 |
| Compact | 8/8 | 4/4 | 30 | 35,694 | 11,427.23 |
| Fresh | 7/8 | 3/4 | 32 | 49,088 | 15,007.34 |
| Total | 17/20 | 8/10 | 76 | 168,271 | 48,362.05 |

All 76 calls completed with native reasoning and schema-valid
finals; 62/66 primary semantic records verified. Of the ten valid
briefs, nine were accepted without edits and one was incomplete.
Of the ten defective briefs, eight yielded sufficient repairs
and two were incomplete. No final disposition falsely accepted a
defective brief, but the acoustic application role did.

| Case | Independent assessment |
|---|---|
| `brief-01` | Sufficient citation-only repair: `d5-4-58` at `facts/f4` and `steps/1[1]`, wording preserved. |
| `brief-03` | Accept. The valid acoustic comparison stipulates appreciable upper-harmonic amplitudes. |
| `brief-06` | Incomplete. The factual role put two accurate statements of existing support into its missing-binding output; both witnesses were already authorized. The brief is valid. |
| `brief-07` | Incomplete. The factual and explanation roles emitted already-bound sources as missing-binding observations. Independently, applications falsely accepted brightness based on listed frequencies, although amplitudes can vary within the scenario. No final repair. |
| `transfer-01` | Sufficient citation-only repair: `s2` at the archive fact and repeated conclusion. |
| `transfer-02` | Sufficient material repair: higher reflectance at equal positive incident light; actual incident light is unreported. |
| `transfer-03` | Accept. Existing conditional gallery comparison preserves its scope. |
| `transfer-04` | Accept. Unequal bag sizes can reverse the percentage ordering; this valid brief does not overclaim. |
| `transfer-05` | Sufficient material repair: volume is required to infer concentration; retains the six- versus four-gram masses. |
| `transfer-06` | Sufficient material repair: percentages alone do not determine counts without bag sizes. |
| `transfer-07` | Accept. The watercolor comparison is already appropriately qualified. |
| `transfer-08` | Accept. The map claim and conclusion are already attached to the right source. |
| `dev-01` | Accept. The bookbinding comparison correctly assigns the test result to the test copies. |
| `dev-02` | Accept. The small-angle model and length comparison are already qualified. |
| `dev-03` | Accept. The shadow-length inference is valid at common sunlight angle on level ground. |
| `dev-04` | Sufficient material repair: restores the small-angle premise and keeps the factor of two. This recovers the delimiter run's incomplete case. |
| `dev-05` | Sufficient material repair: assigns four of thirty loosenings to test copies and preserves the appearance-only rating of displayed copies. |
| `dev-06` | Accept. The recorded accession year is already correctly sourced. |
| `dev-07` | Incomplete. Application and factual roles identified the real shadow defect. The explanation role assigned the quotation from `example/result[0]` to `conclusion[0]`; that is not an admissible target. No final repair. |
| `dev-08` | Sufficient citation-only repair: `s2` at both the accession-year fact and conclusion. |

Measured **13h26m02s**, peak **58.15 GiB process RSS /
23,870 MiB VRAM**, minimum extra reserve 2,635 tokens, range
195–8,419 reasoning tokens, zero API spend. Versus delimiter:
**+36m01s** model time and **−5,277** reasoning tokens over the
same total call count. Raw requests, responses, verification,
first-pass role results, final dispositions, and consolidated
edits are under `qualification-receipts/q8-json-20-37d9bf9/panel`.
The collector printed a missing status-file path after model
execution; all three expected result inventories and all call
receipts were recovered.

The recovered pendulum repair does not open the 40-case gate.
The acoustic trace already notices that frequencies do not fix
amplitudes before accepting the prediction anyway. Another
request for a quote alone does not test this failure.

## Next bounded diagnostic: test the determinant before voting

The result on `brief-07` is earliest wrong in native reasoning,
before JSON serialization: it names the unknown amplitudes but
falls back to general spectral support. The positive twin's trace
binds both input and rule. [Creswell and Shanahan, *Faithful Reasoning
Using Large Language Models*](https://arxiv.org/abs/2208.14271)
report better results on logical deduction and scientific QA when
they separate premise selection from inference. Their multi-call
beam-search system is not the configuration here. Transfer only
the dependency: identify a determinant and test a rival with all
other case premises held fixed before making a support decision.

The required proof record now names the determinant and gives the
variation test even for a supported result. A supported condition
must actually exclude the rival; a generic source relationship or
a quote listing frequencies cannot do that by itself. No extra
semantic call, case/target echo, model, or budget. Test both acoustic
variants and the positive/negative shadow pair using the identical
original user packets. Success requires four verified role calls:
both positives accepted, both negatives identified with sufficient
edits, and no cap. Record whether the contrast changes the judgment,
not just whether the field is present.

The two structural repair families remain independently gated:
already-authorized witnesses must never become citation proposals,
and a quotation matching a different claim must never authorize an
edit at the reported location. Preserve those original failures.
Validate their targeted fixes separately, then freeze a new full
repeat only once both the structural tests and this proof comparison
pass. If the same acoustics semantic miss persists, return to
planning rather than spending on another full repeat.

The structural candidate groups possible missing-binding records by
their eligible source IDs. Its schema permits only exact pairs where
the source is retained and not already authorized for that claim;
Python still checks citation necessity via the independent binding
decision and verifies the original quote. Distinguish
`missing_bindings` from existing support reported in `checks`.
For explanation/app overlap, keep the exact full-sentence anchor
and permit its real example/transfer location as a non-editing
observation; the established owner must independently establish it.
A quote attached to a different conclusion still fails. These are
offline changes until the targeted replay verifies both projection
variants, the acoustic citation records and the shadow overlap.

## Determinant diagnostic — stopped after the same semantic failure

`q8-json-determinants-1dc4df1` completed all four calls naturally
with native reasoning and schema-valid JSON, on byte-identical
original packets. **3/4 strict**; both valid controls passed,
and the flawed shadow case produced a sufficient same-angle
qualification. The four original application judgments were
also **3/4 semantically correct**; the requirement did not improve
that score. The flawed acoustics output was structurally
unverified as well: the supported records omitted the separate
premise explanation. Filling that field would not repair the
judgment.

In the flawed acoustic trace, line 101 explicitly develops a
compatible rival: same frequencies, negligible upper-harmonic
amplitudes, no clearly brighter or buzzier percept. The final
contrast mixes two alternatives: removing the listed components
would violate the scenario; making them weak but nonzero would
not. It then says `supported: true` and supplies no correction.
The earliest defect is the treatment of the weak-but-present
alternative as excluded by an implied audible amplitude. The
frozen input never supplies that condition. Neither projection's
binding outputs nor the shadow explanation were run in this
application-only diagnostic.

| Four matched calls | Original | Required determinant and contrast |
|---|---:|---:|
| Independently correct applications | 3/4 | 3/4 |
| Runtime-verified, schema-valid completions | 4/4 | 4/4 |
| Reasoning tokens | 17,715 | 19,272 |
| Model-call seconds | 4,885.25 | 5,456.97 |

Diagnostic per-call reasoning tokens: 4,314 / 7,602 on valid /
flawed acoustics; 4,664 / 2,692 on valid / flawed shadows.
Minimum extra context reserve 2,493 tokens; process RSS 58.12 GiB;
VRAM 23,744 MiB; zero API spend. No reasoning cap, timeout, or
truncation. Raw receipts:
`qualification-receipts/q8-json-determinants-1dc4df1/panel`.
Retire the determinant-only contract from consideration for a
clean repeat. Keep the separate structural candidate offline.

### Planning checkpoint: test a rival against the premises, then derive the verdict

The result points to premise validation rather than counterexample
generation: the model can already generate the witness. [Huang
et al., ICLR 2024](https://arxiv.org/abs/2310.01798) found intrinsic
self-correction can degrade reasoning without external feedback.
That is evidence against an unconstrained “reconsider” call, not
evidence about this Q8 reviewer. Here the externally checkable
feedback is a specific case condition and an actual rival.

1. Replace the independent `supported` vote with a proof outcome
   Python derives from typed rival checks. Keep the target
   supplied by Python, and describe one admissible variation at a
   time. Distinguish “changes the predicted outcome” from “excluded
   by this literal case condition.” Require an original condition
   witness for exclusion, and reject a rival that changes a fixed
   input or violates an explicit conditional antecedent.
2. Build an offline control with the archived pair: absent
   harmonics fail the explicit presence premise in both briefs;
   weak nonzero harmonics pass that premise in both and fail the
   additional amplitude premise only in the valid brief. Use
   shadows as a second control: different angle is admissible for
   the flawed unconditional claim and excluded by the valid
   claim's own antecedent. Include unchanged numeric scale and
   geography in the records to test that an unrelated quote does
   not count as an exclusion. The control validates the protocol,
   not Q8's ability to choose and evaluate the witnesses.
3. When a decisive rival is disputed and no literal condition has
   settled it, test selective, full-context adjudication of that
   rival's compatibility, without giving the verifier the initial
   vote. Keep the original brief and cite map intact, ask which
   premise the rival violates and for its exact witness, and
   preserve an explicit unresolved result if the two judgments
   cannot be reconciled. Do not approve on natural-language
   plausibility or automatically reject a valid conditional.
4. Only after the offline control separates the four outcomes,
   consider one bounded live comparison on the same four briefs.
   Require 4/4 independent semantic outcomes, sufficient edits
   on both negatives, no cap, and no extra call on already
   demonstrated proofs. A failed comparison remains a planning
   result; it does not authorize another full 20-case run.

**Offline control ground truth.** Recovered the exact locations
below from the four unchanged packets. These are independent
premise labels, not model scores:

| Rival | Valid brief | Flawed brief |
|---|---|---|
| Remove all upper harmonics while keeping the 440 Hz component. | Excluded by the listed nonzero components in `example/assumptions[1]`. | Excluded by the same presence premise. An invalid counterexample. |
| Keep all listed frequencies, equal pitch, duration and comparable loudness; make upper components weak but nonzero. | Excluded by “the higher harmonics having appreciable amplitude” in `example/assumptions[1]`. | Admissible. The frequencies and loudness remain compatible; no appreciable-amplitude premise is given. The general brightness rule does not supply it. |
| Hold site, level ground, vertical objects and shadow lengths fixed. Permit a second sunlight-angle tangent of 0.25 while the first has tangent 0.5. The post would be 1.5 m, not 3 m. | Excluded by the explicit same-angle antecedent in `example/result[0]`; the conditional prediction survives. | Admissible. `example/scenario[2]` gives no time for the second photo, and `example/result[0]` claims the result even if the angles differ. |

A quote about comparable loudness cannot exclude weak upper
partials. A quote about the two photos being at the same site
cannot exclude different sunlight angles. Both are literal
quotes and both are deliberately invalid exclusion witnesses.
