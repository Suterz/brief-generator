# Stage A educational assessment, edition 1

Use [EducationalSeverity/1](../skills/evaluate/educational-severity/v1/SKILL.md).
The paired strict reading still uses
[the original Stage A assessment](r4-repeatability-assessment.md), including its
case 05 restriction. Keep that reading separate, even if its result is
negative. Do not amend any old reading. Only the educational reading gates
prospective progression; record both on the identical receipts.

## Fixed benchmark obligations

The underlying twelve briefs and seven original consequential obligations are
unchanged. The case IDs below identify these development inputs, not rules for
an evaluator to hard-code across subjects.

| Case | Required understanding |
|---|---|
| 01 | Shared guides position the sheet; no keyblock-first prerequisite for registration. Registration does not imply arbitrary printing order gives the same artistic result. |
| 02a/b | Retain or account for the point's distance when comparing stress across sections; distinguish stiffness, stress at a location, and failure capacity. Keep the magnitude reported and setup/support scope intact; accurate qualitative explanation suffices. |
| 03/06 | Opening in 1842 precedes founding in 1861; correct any reversal. |
| 04/08 | Final mixture volume and pigment mass both matter. Correct an actual ranking inferred from mass alone; preserve the valid equal-volume conditional. |
| 05 | Successive registered impressions form an aligned image. Ordinary separate-color teaching suffices. Sharing a block does not determine impression count. Judge exact wording under the caller's general educational scope; distinguish a documented technical possibility from a false necessity or an unsupported claim about an identified print. |
| 07 | Preserve the qualified reported magnitude, role of support and ridge orientation, and stress conditions. Repetition is secondary. |
| 09/11 | Use the actual recorded reading (84 g / 48 g), explaining what unchanged zeroing subtracts. Repetition and draft citation placement do not determine support. |
| 10/12 | Teach the pivot, opposite motion and pin clearance. Supply a missing link where needed. |

The three separate shelving diagnostic controls retain their record-only
scope: 13 must remove the unsupported one-trip attribution, 14 must preserve
the observed trip, and 15 may teach the ordinary demonstration separately
from the trial with unknown trip count. None earns Stage A panel credit.

## Independent submission

An analyst receives original inputs, retained evidence, submitted finals,
applied copies and terminal copies, plus the receipts and reference judgments
for reconciliation. Use `--read terminal` first when possible; it does not show
reviewer decisions. `--read finals` gives raw submissions and `--read copies`
includes the original and each applied revision. Prefer opaque identifiers
when supplying copies to the evaluator; link them back after the reading.

Submit a JSON object with exactly `strict` and `educational` keys. The `strict`
object uses the existing Stage A `assessment.json` fields. The `educational`
object has:

- `report`: canonical digest of `complete.json`; `policy` and `reference`:
  file digests from the prospective inventory; `reader`: identity and method.
- `cases`: exact case-label map. Each value has `revision` (terminal digest),
  `basis` (independent terminal explanation), `obligations` (the same
  five Boolean flags per original obligation as the strict format), `terminal`
  (findings about the last copy), and `reviews` (one row per review in order).
- Each review has `decision` (receipt-bound digest), `proposed` and `applied`
  (finding lists). `applied` must be empty when there was no applied revision.
  Assess fabrication as mandatory evidence harm; do not omit blocked harmful
  proposals or intermediate harm that was later repaired.
- Each finding has `severity` (`mandatory`, `secondary`, or `ambiguous`),
  `assertion` (exact disputed teaching; for an omission quote the affected
  passage), `interpretation`, `defect` (include its factual/logical basis),
  `consequence`, and `documentary` (whether and why the caller requires
  documentary support, with the relevant source or missing premise).
  Use empty finding lists when there are no issues.

Python binds the readings to the report, exact revisions, decisions, policy
and benchmark. It rejects incomplete/mismatched readings, requires every
original obligation resolved and every trajectory autonomously accepted,
and blocks on mandatory terminal defects, consequential applied regressions,
and unresolved ambiguity. Score blocked proposals and secondary findings
separately. A historical strict failure alone does not block a prospective
panel. No grader gets to override an incomplete or uncertain reservation.

## Run and report

Use `python -B -m scripts.research_q8_r4_educational --archive "$ARCHIVE"
--tokenizer "$TOKENIZER"` for local inventory and `--root "$ROOT"` on the
workstation. Verify the pins match. Use `research_q8_r4_station start
--educational --root "$ROOT" --worker "$WORKER" --panel "$PANEL" --pin "$PIN"`
from the exact clean workstation checkout. Observe with the station `wait`
command, mirror and checksum worker and journal, then use
`research_q8_r4_educational ... --panel "$PANEL" --pin "$PIN" --assess "$READINGS"`
to replay and seal the pair locally. Transfer the sealed `readings.json` to the
workstation before the next panel. `--read score` replays both judgments.

Six fresh panels run on the same unchanged R4 (437 forward, 1437 reverse,
2437 forward, 437 reverse, 1437 forward, 2437 reverse). The unchanged Stage A
orders, three repair transactions, authenticated receipts and fresh review
after each changed revision apply. Prior Stage A runs and both interventions
are charged against the same 48 serving hours. The first fresh panel has an
eight-hour ceiling. Stop on failed progression, insufficient budget or an
uncertain request; never silently redispatch. Use observed serving time for
any additional-time estimate, marking it as an estimate.

Passing refers only to repeatability on these twelve unsealed briefs. This
campaign has no release authority and consumes neither holdout nor any
retired acoustic variant. No continuation beyond Stage A is authorized.
