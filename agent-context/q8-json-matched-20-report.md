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
