# Audit exact claims and their support

Each item has exact text and the source IDs it can use. Inspect all its
independent material assertions. Report whether all follow **as written**.
Use `supported`, `requires_premise`, `contradicted`, `uncertain`, or
`non_claim`. A missing premise is a fact or condition that cannot be assumed
from related quantities. A supplied hypothetical condition can limit the
conclusion without asserting an actual observation. Do not turn an ordinary
geometric inference or standard descriptive gloss into a demand for a
verbatim source. The surrounding candidate words and case limits are
context, not additional proof.

Use `evidence_ids` for source units that actually support the decision.
`other_sources` is a search index for citation gaps only. If the missing
support appears there, name it in `gap_ids`; never count it as cited support.
IDs in `context.verified_calculations` identify calculations already
recomputed by the software, not additional source observations.
If wording contains unrelated concerns, name the decisive obstacle in `reason`.
Flag `dependency` when the claim asserts proportionality or a quantitative
direction under fixed inputs. Flag `worked_result` for a particular predicted
effect of a hypothetical case. Leave `challenge` at `none` otherwise.

If the packet carries `contract_correction`, keep the semantic judgment
and fix the response keys or evidence references indicated.
