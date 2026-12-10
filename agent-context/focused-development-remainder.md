# Completed development cohort before historical replay

`focused-remainder-64cf045` processed the remaining 24 frozen
development briefs in 5,220.93 model seconds (~87m01s).
Independent review found **23/24** correct dispositions: all 12
valid accepted, all 11 material defects routed with a decisive
finding and at least one sufficient correction, and one safe
incomplete on the citation-only case. Redundant model proposals
should still not be blindly applied: one transport replacement
mentioned total trip time without the rider-count condition,
while the other findings supplied the full throughput
relationship. No repair was applied in this benchmark.

Across all 40, the original recorded dispositions agree **38/40**;
the separately preserved cartography alias rescore gives **39/40**.
All 20 valid briefs were accepted. All 19 material defects were
recognized and had a sufficient actionable finding; one that
was initially held for an identifier contract error is now valid
under the deterministic rescore. No flawed input was accepted.
The only remaining incomplete disposition is the one citation
repair. Total original model-call time was 8,743.56 seconds
(~2h26m), excluding prior tuning, loading or further review.

## Why the library result is incomplete

In the plain-facts task for `case-791e35309d24`, the `CITATION`
line selected `s1` and correctly quoted `s1`, while its explanation
said that **`s2`** is the excerpt that supplies the missing support.
The declared-fact and prose-binding tasks correctly identify `s2`.
This is not the cartography alias error: `s1` is a real, already
authorized passage and does not establish Sunday closure. Never
coerce it into `s2` or disregard the failed task.

The earlier `focused-routing-63c77b8` plain-facts response on the
same case used exactly identical runtime identity, settings and
model-facing messages. It correctly emitted `s2` and the unique
supporting witness. This demonstrates output variability, not a
new prompt or capacity defect. The strict incomplete decision
would prevent a release under the new architecture.

## Only one bounded protocol retry

`research_protocol_retry.py` verifies that the original task
completed but its finding did not parse, checks the original
packet/messages and runtime fingerprint, and reissues that one
work item with no corrective hint or changed prompt. All
other captures and dispositions stay frozen.

**Prediction:** the model gives a valid `s2` witness and the already
verified tasks then resolve to citation repair. Count the first
failed response, retry cost and separate final score. If it fails
again, preserve the incomplete outcome: no further prompt variants,
silent overrides, holdout access or production deployment. Before
a costly historical run, verify the exact result and review the
proposed fixed candidate on a small historically difficult pair.
