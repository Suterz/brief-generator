# Autonomous brief qualification

The frozen standalone reviewer runs are regression diagnostics. Their
scores do not determine whether this workflow may enter evaluation.
Start from original benchmark-v2 bundles and immutable snapshots.

**Prediction:** the production repair loop can correct at least one
material or citation defect within three repair tickets, while intact
positive controls deliver without edits. A first-pass miss that survives
to release is still a workflow failure.

1. Use the educational profile for the initial decision and exact,
   actionable findings. Pass those findings directly to the existing
   frozen-evidence repair function; neither the harness nor a person
   edits the brief.
2. Run a fresh independent review of each changed brief without prior
   judgments or repair explanations in its prompt. The shared ledger
   caps automated repair actions at the existing three tickets.
3. Record the release or hold before issuing a separate final audit.
   The auditor uses a different task and sees only the outcome,
   original evidence and case conditions, never the expected label or
   earlier findings. It checks source witnesses and educational clarity.
   This is procedural independence on the same local model, not an
   independent model or human adjudication.
4. Count a released unchanged flawed control as incorrect even if the
   blind auditor misses it. Evaluate withheld drafts too, so an
   unnecessarily withheld correct result is measurable.

The first live run selects the five flawed controls, their five matched
positives, and the valid PCM idealization. All selected cases run through
the loop, even if individual initial reviews fail. A passing screen needs
clear and correct final delivery of those controls and a verified repair,
not perfect first-pass classification. Initial decisions, repair tickets,
convergence, independently verified repairs, final factual and clarity
outcomes, material and citation escapes, and withholds are reported
separately. Timing, tokens, and call attempts are split across initial
review, repair/re-review, and final audit.

A screen pass expands to the full 35-bundle cohort; it does not by
itself authorize story intake. A screen failure preserves the original,
each draft, findings, snapshots, audit, and final verdict. Sealed
controls are not read by this experiment. The original strict gates and
their receipts stay unchanged. There is no media generation.

## Failure-focused development and final validation

Use `evaluate_brief_workflow.py --retry-from <prior-run-directory>` in a
fresh output directory. It uses the prior run's hash-bound final
outcomes to select exact unresolved variants, including withheld and
incomplete cases. A clear and correct release is excluded even if the
initial reviewer disagreed with the label. Re-run a previously successful
neighbor only when needed to check a suspected regression. Targeted
reports are development evidence and cannot authorize validation.

After those failures are resolved, run the same candidate on **all 35
bundles in a fresh directory**, without any selection flag. Only a
passing complete run may invoke `validate_brief_workflow.py`. That
command verifies the cases, outcome hashes, runtime and exact reviewer
and auditor before accessing the existing sealed packets. It adapts
each synthetic claim and original excerpt into a normal frozen brief
fixture without changing its evidence or granting extra citations.
Unverified context remains labeled background, not evidence. The same
review–repair–re-review and final audit run before the scoring key is
opened. Initial reviewer scores stay diagnostic in the sealed run too.
