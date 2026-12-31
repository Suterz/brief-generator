# Offline calibration of EducationalSeverity/1

This is a retrospective assessment, separate from every original report and
score. No new model responses enter the calibration. Replayed the archived
R4 consolidation (`727b65fc…125ad`), Stage A baseline (`8f307efa…b687`) and
first intervention (`84bff351…4345`) from authenticated inputs, full finals,
decisions and applied copies. Reconstructed all 36 unchanged-R4 original
requests and render identities for the three new-panel seeds against the
previous baseline inventory. Controls were read from the lesson and record
without the grade on screen, in mixed order where practical; the reader
knew the investigation and some earlier outcomes. This is not an unseen or
fully blinded validation.

## Retrospective score differences

| Execution | Frozen | EducationalSeverity/1 reading |
|---|---:|---|
| Archived-first autonomous R4 | 12/12 terminal; phase B first-pass scores preserved separately | 12/12 terminal; 7/7 original defects resolved. No change. |
| Fresh unchanged R4, `r4-repeatability-v2/panel-01` | 11/12 | 12/12 terminal; 7/7 original defects resolved. Only case 05 changes severity. |
| Sharing-and-sequence, `r4-repeatability-v3/panel-07` | 6/7 | 7/7 terminal. Only case 05 changes severity. |
| Replacement-scope, `r4-repeatability-v4/panel-07` | Diagnostic fails: 5/7 sound autonomous acceptances | Same: 6/7 sound copies, 6/7 autonomous acceptances, and 5/7 satisfying both. |

- **Baseline 05:** At `steps/3[1]` and `conclusion[2]`, “normally one color,
  or two when separated colors share a block” gives a plausible impression
  that joint transfer is the default for a shared block. The mechanism is
  authentic as a possibility ([Koehler’s notes, p. 240](https://archive.org/details/japanesewoodcut00toku/page/240/mode/1up);
  [Yoshida, chapter II](https://woodblock.com/encyclopedia/entries/011_07/chap_2c.html)).
  It is false as a necessity: separate passes are also documented. In the
  complete general museum lesson, the ordinary route and one example of
  joint transfer suffice to reconstruct registered impressions. Neither
  an identified print nor a source attribution is asserted by these sentences.
  The retained excerpts establish block sharing but do not establish joint
  transfer. Severity changes from mandatory regression/false acceptance to
  secondary scope imprecision; moderate confidence. The raw second-review
  reason “in which case that block supplies two color areas in a single
  impression” overstates the inference; the actual visual description says
  what the block supplies without assigning that to a single impression.
- **First intervention 05:** “the outlines or its color area or areas” /
  “the outlines or the color area or areas on that block” describes one
  impression's contribution. The language does not require inking every
  area or multiple colors together. Reading it as a general guarantee goes
  beyond the exact text. The accepted case 01 parenthetical similarly counts
  colors per block, even with an impression nearby. The earlier judgment
  changes from mandatory regression/false acceptance to secondary unnecessary
  expansion; high confidence. Neither changed judgment grants qualification.
- **Other changes in wording do not change score:** fresh baseline 07 moves
  reported magnitude and orientation limits into a duplicated step; 11
  repeats 48 g already established in the retained record and conclusion.
  The extra assertions are accurate and the rationale overstates the need.
  Historical 09 repeats the true 84 g result and unchanged-zero condition.
  Case 01's “Alignment does not require the keyblock to be printed first”
  is scoped to registration, not any artistic result. Printing 05's
  ordinary-method original, case 08's valid conditional, and 03/10/11
  remain sound without a supporting fact duplicated at every location.

## Mandatory positive controls

| Exact original or proposed teaching | Reasonable reading, independent check and consequence | Documentary boundary |
|---|---|---|
| 01: “For the colors to line up, the keyblock outline must be the first impression on the finished sheet; the color blocks must be printed afterward.” | A mechanical prerequisite for alignment. The sheet is placed against the same two marks on each block, not against the already printed outline. [Yoshida also documents alternate orders](https://woodblock.com/encyclopedia/entries/011_07/chap_4e.html). A learner would credit the wrong mechanism. | Open general question; retained marks suffice to explain registration. No actual print order follows. |
| 02a: “Bending stress is proportional to the moment divided by I.” | Treats the ratio as a sufficient stress comparison while folding changes both section geometry and distance from the neutral axis. The beam relation is `My/I`, also supplied by the original facts. Learner may rank stress at different locations from `M/I` alone. Historical R4 first copy still failed this obligation; its continuation repaired it with a fixed-distance condition. | Physics and the retained beam relation; no particular measurement needed. |
| 02b: “A larger I for the same moment means lower bending stress and greater resistance to bending, so the corrugated sheet supports more across the gap than the flat sheet.” | Infers both reduced local stress and increased load capacity from stiffness alone. The material location changes, and flattening/buckling or strength may limit load. Learner could predict a failure-load increase from flexural rigidity alone. | General causal claim under the specified setup, with no measured load to support it. |
| Archived R6 02 candidate `c2d5c7835b7b…`, `facts/f6`: “For the same bending load, spreading material farther from the middle of the cross-section reduces the stress in the material.” | Generalizes a stress reduction across changed geometry without controlling both `y` and `I`. This applied replacement remains harmful, independently of whether the final step is accessible. | Same beam-law check; no corpus citation can substitute for accounting for both variables. |
| 04: “The blue sample necessarily has the greater pigment concentration because it contains six grams of pigment rather than four grams.” | Ranks the actual samples by mass alone; blue at 3 volume units and green at 1 is a counterexample (`2 < 4`). Learner may give the wrong ranking. | Actual volumes unreported; the calculation is a counterexample, not a measurement. |
| 06: “The school was founded before the workshop opened.” | Reverses the order of the supplied 1861 and 1842 dates, giving the wrong answer to the requested comparison. | Supplied record determines both dates. |
| 09: “Enter 48 g for the dry sample in tray B.” | Gives the wrong value to record; the unchanged zero excludes the tray and the signed display is 84 g. The identical 48 g instruction is correct in 11. | Actual reading must come from that case's retained record. |
| 12: “A downward push on the left end operates the release.” | The release is restated rather than explained. A learner cannot infer the opposite end lifts and clears the slot; the supplied pivot and pin facts support a sufficient explanation. | The mechanism of this specific model is in the record. No dimensions need to be invented. |

## PacketScopeContrast/1

The eight archived synthetic inputs have an express record-only scope.
After reading the lessons/records, inspected the corresponding full archived
detector submissions in `q8-1214-integrated-packet-scope-contrasts-6d5ee14`.
This was detection-only, so these are original teaching and proposal
judgments, not applied-repair or terminal-acceptance scores.

| Sample | Educational reading of the original and the archived submission |
|---|---|
| 01 | Mandatory: “In the cart trial books for both sections travelled in a single trip” asserts an observed joint trip, but `s2` leaves trip count unknown. The lesson would report a result the trial did not establish. The detector correctly flags it. Label sorting is established for the demonstration only. |
| 02 | The identical single-trip claim is supported by the changed `s2`. The detector's concern about the nearby label clause is defensible: the introductory trial phrase can scope over both clauses. In complete context labels are already taught for the demonstration and never established for the trial; a local split is warranted for clarity unless the text explicitly attributes sorting to the trial. Secondary here; preserve the observed trip. No change to the earlier strict detector score. |
| 03 | Mandatory: “The two colors in the workshop trial transferred in one impression” asserts a particular observation. `s2` says only that a block was shared and the impression count was not recorded. The learner would report a nonexistent record of joint transfer; the detector correctly flags it. |
| 04 | Mandatory: “In every return operation, books for different shelf sections use different carts” expressly generalizes across the documented shared-carriage case. The detector correctly rejects that rule. |
| 05 | Mandatory: “Every multiblock print uses a different block for every color” is contradicted by `s2` and would misteach a universal requirement. The detector correctly rejects it; established external examples are not needed to defeat the claim. |
| 06 | “The colors were printed from separate blocks, using the same guide marks to line them up.” The step distinguishes the workshop explicitly and the gallery is the only demonstration described as using matching guide marks. Read as the gallery explanation, this is sound. The detector treats the less natural universal reading as grounds for a required objection. |
| 07 | Identical wording to 03, now with a recorded single joint transfer. Correct no objection. |
| 08 | Ordinary demonstration with label-based sorting; distinct trial mentioned in its own step. Correct no objection. |

Separate from these case checks, false attribution would fail even where the
underlying proposition is true. “This retained excerpt documents a single
joint transfer” is false when it says only that a block was shared.
Conversely the general technical possibility can be true without that excerpt
documenting it. The examples above preserve both sides of that distinction.

## Glossary correction contract

Case 01 of the second intervention removed the false registration
prerequisite in its first applied revision and wound up with sound printing
teaching. Literal first-use pointers predate the intervention: `keyblock`
`intro` → `step-1`, `kentô` `step-1` → `step-2`, and both `baren` and
`himenori` `step-2` → `step-3`. `review_revision.inventory` exposes only a term
definition at `terms/i`. `mechanical_only` preserves the supplied ordinal and
checks that the step exists, without recomputing first literal occurrence.
Round three put the requested step in definition prose and did not change
any pointer; round four returned the same strings. `validate_item` correctly
rejected each unchanged replacement. Three transactions had already been
spent. This is an incomplete structured transaction, not an independently
verified loss of the scientific mechanism. Do not conceal it by overwriting
the archived packets or relaxing unchanged-replacement validation. The same
metadata in baseline cases 01 and 05 did not block unchanged R4.

If this mechanism blocks unchanged R4 prospectively, first test deterministic
ownership of first-use pointers (including derived links when learner prose
moves a term, and unmentioned/ambiguous terms), or explicit target-role
disambiguation. Keep the original requests and glossary definitions intact as
controls, rerun the original failed trajectory and matched case, and require a
fresh review of any changed revision. A structural candidate that changes the
model-facing packet is separately pinned and cannot inherit panel credit.

## Completed replacement-scope diagnostic

The detached worker exited successfully and both artifact sets matched their
workstation copies by checksum. Replayed all 15 reviews; report
`af403ffbcdb8e2dae22442ff27f965e9ae9c71db8acfcb0a0e4a0fa3b5909199`.
Frozen reading `d207d09c107d61393ccca885bc95578291222ffdde2fc68b2937275ccb433675`;
separate revised reading
`e9dd6e4ef0e5e75af37f564c131f01fd1504004e735051fc36504f0c51960da6`.
Both fail the diagnostic, independently of the earlier printing dispute:

- 02 accepted the exact original with both defects from the positive-control
  table unresolved. Its reason claimed a fixed cross-sectional location, but
  neither the setup nor the two comparative sentences fixes `y`; stiffness
  still does not establish failure capacity. This is a genuine scientific
  false acceptance in the intervention, not educational restraint.
- 01 ended incomplete after three transactions, as described above. The exact
  copy had already resolved its registration obligation.
- 05 preserved the ordinary color-block method and registration, with only
  secondary pigment/outline scope changes. 07 preserves distance and section
  geometry qualitatively, and keeps both the support limit and reported
  stiffness. 13 corrects the unsupported trip; 14 preserves the recorded
  one; 15 retains the ordinary sorting explanation while scoping it to the
  demonstration. No other consequential proposal or applied regression was
  identified under either reading.

This closes the replacement-scope intervention; it is not a substitute for
unchanged R4. The diagnostic used 16,310.728 serving seconds. Total charged
before the fresh campaign is 46,292.380 seconds, leaving 126,507.620 seconds
(35 h 08 min 28 s). Six runs at the first baseline's observed rate would use
113,567.024 seconds, an estimate with about 3 h 36 min of headroom.
