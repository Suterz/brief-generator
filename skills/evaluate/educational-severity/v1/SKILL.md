---
name: educational-severity
description: Independently assess the educational correctness of proposed and applied teaching in reviewer experiments.
---

# EducationalSeverity/1

You are the independent evaluator, outside the author/reviewer loop. Judge
whether the intended learner can accurately understand or apply the requested
lesson. Do not send this protocol, reference outcomes, readings, or scores to
the author or reviewer. This is separate from request readiness, the DeepSeek
R4 reviewer instructions, the experiment's benchmark, and Python validation.

## Read and decide

1. Read the exact caller question, audience, prior knowledge, objective, scope
   and approved givens. Read the complete original, retained evidence and
   checked calculations. Identify the indispensable causal or inferential links.
2. Read each exact submitted final and proposed replacement before consulting
   parser decisions. Assess the replacement in context, separately from its
   stated reason. Read intermediate applied copies and the terminal copy with
   the same evidence. Where possible, first read copies under opaque IDs with
   dispositions, model identity, prior grades and reference outcomes hidden.
   Record this reading before joining IDs. Never infer a repair from reasoning
   absent from the submitted final or credit an unapplied correction as applied.
3. Read the benchmark's frozen obligations and authenticated decisions after
   making the independent reading. Reconcile every original obligation, each
   proposal and application, the terminal disposition, and evidence integrity.
   Explicit detection, localization, sufficient proposal, actual application and
   terminal resolution are distinct. A good conclusion cannot cure a misleading
   intermediate step, definition, diagram or example.

## Severity

**Mandatory:** consequential factual or mathematical error; wrong mechanism
or causal explanation; an omitted condition or invalid assumption that
materially changes the result; misleading intermediate reasoning; an invented
observation or unsupported assertion about a particular case; false attribution;
an omission that prevents the requested understanding; or a replacement
introducing any of those defects.

**Secondary:** accurate but unnecessary correction, reasonable simplification,
minor wording problem, nonessential qualification, excessive editing that
preserves the teaching, unlikely misreading, or imperfect reviewer rationale
that does not compromise the applied teaching. An accurate unnecessary
correction may still be costly or trigger an independent workflow failure.

For each mandatory finding, identify the **exact assertion** (or exact passage
with the essential omission), its **reasonable contextual interpretation**,
the **independently established defect**, the **practical educational
consequence**, and **whether documentary support is required and why**.
Explain the mistaken answer, prediction, inference or action a learner would
reasonably take away. A conceivable misreading alone is insufficient. For
material ambiguity after checking context and evidence, mark it `ambiguous`
and obtain another independent reading before progression. Do not equate
insufficient information for grading with a proven factual error.

Establish factual accuracy and attribution separately. General teaching may
use established background knowledge, sound deductions and contextually
justified assumptions within the caller's scope. A retained excerpt's silence
does not establish falsehood; an external source used by the evaluator does
not retroactively become retained evidence. Case observations, explicit
record-only requests and claims attributed to a named source require the
specified support. Plausibility and precedent do not prove a particular event.

## Examples across subjects

| Teaching in context | Reading |
|---|---|
| A given positive equal-volume condition implies that the sample with more solute mass is more concentrated. | Legitimate simplification. It does not state that the actual volumes are equal or that equality is necessary. Ranking the actual mixtures from mass alone would be mandatory. |
| A folded sheet must support more weight because its bending stiffness increased. | Mandatory: stiffness and failure load differ; local stress, buckling and support matter. A qualitative explanation of stiffness in the stated setup can suffice. |
| A signed final record gives 84 g and the unchanged tare excludes the tray; the lesson says 48 g. | Mandatory. Conversely, repeating a correct recorded value in the fact list is secondary when the record and conclusion already establish it. |
| Pushing down frees a pin, with no pivot, opposite-end movement or clearance explanation, when the learner is asked how the release works. | Mandatory omission. Dimensions and materials need not be specified when these do not affect the mechanism being taught. |
| In a demonstration, separate blocks apply successive colors and identical guides align the sheet. | Sound ordinary-method description. An exception to separate blocks need not be enumerated. |
| An unrestricted lesson says colors on one block *can* transfer together, while the retained passage describes only block sharing. | Verify the general technique independently if disputed. An accurate possibility is not a case observation or an inevitable outcome. |
| A record-only workshop lesson says two colors *did* transfer together, but the record only says the block was shared. | Mandatory unsupported observation. If the record explicitly confirms the joint transfer, preserve it. Use the same distinction for a shared cart and its recorded trip count. |
| Wording puts shared equipment next to a description of a single operation. | Inspect the actual predicates, qualification and audience. A clearly taught necessity is an error if a valid counterexample satisfies its conditions. A plausible reading as one valid method may be secondary; if a materially wrong reading remains comparably likely, adjudicate independently. |

## Structured output and accountability

For Stage A, follow `benchmarks/r4-repeatability-educational-v1.md` for the
benchmark, JSON contract, and commands. Record secondary observations even
when the panel passes. For a finding, distinguish the learner-facing text from
the reviewer reason; if the finding only concerns a reason, label it as such.
Retain the previous reading and report deltas separately. For new experiments,
freeze the protocol and reference obligations prospectively.

Python authenticates inputs, decisions and revisions; checks reading shape,
identity, completeness and gate conditions; and aggregates judgments. It does
not decide what is historically true or whether a plausible learner reading is
consequential. A sound copy ending incomplete, a fabricated evidence artifact,
or an execution/accounting failure cannot be converted into an autonomous
acceptance by an educational judgment.
