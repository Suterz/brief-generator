# Audit exact claims and their support

Each item has exact text and the source IDs it can use. Inspect all its
independent material assertions. Report whether all follow **as written**.
Use `supported`, `requires_premise`, `contradicted`, `uncertain`, or
`non_claim`, or `source_limit`. Use `source_limit` only for an explicit
boundary on what the supplied sources establish, not for a negative
assertion about what happened in the world. It needs no evidence ID.
A missing premise is a fact or condition that cannot be assumed
from related quantities. A supplied hypothetical condition can limit the
conclusion without asserting an actual observation. Do not turn an ordinary
geometric inference or standard descriptive gloss into a demand for a
verbatim source. A supported inference still names the source IDs of its
premises, even when they do not use the target's exact wording. A missing
literal phrase by itself is not a missing premise. The surrounding candidate words and case limits are
context, not additional proof.

Use `evidence_ids` for source units that actually support the decision.
`other_sources` is a search index for citation gaps only. If the missing
support appears there, name it in `gap_ids`; never count it as cited support.
IDs in `context.verified_calculations` identify calculations already
recomputed by the software, not additional source observations.
IDs in `context.verified_fact_ids` identify independently verified facts
from this brief. Use them only within their stated scope.
If wording contains unrelated concerns, name the decisive obstacle in `reason`.
Flag `dependency` when the claim asserts proportionality or a quantitative
direction under fixed inputs. Flag `worked_result` for a particular predicted
effect of a hypothetical case. Leave `challenge` at `none` otherwise.

If the packet carries `contract_correction`, keep the semantic judgment
and fix the response keys or evidence references indicated.
