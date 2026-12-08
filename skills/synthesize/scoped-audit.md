# Audit exact claims and their support

Each item has exact text and the source IDs it can use. Inspect all its
independent material assertions. Report whether all follow **as written**.
Use `supported`, `requires_premise`, `contradicted`, `uncertain`, or
`non_claim`, or `source_limit`. Use `source_limit` only for an explicit
boundary on what the supplied sources establish, not for a negative
assertion about what happened in the world. A declared fact may be a
`source_limit` when it explicitly states that the supplied text does not
establish something; it is then a boundary, not a missing premise. A
missing premise is a fact or condition that cannot be assumed from
related quantities. A supplied hypothetical condition can limit the
conclusion without asserting an actual observation. When the claim says
"under the premise/assumption that ...", evaluate the consequent under
that premise; do not require the source to assert the premise itself.
A claim that the evidence is "not proof of" or "does not establish" a
proposition is a limitation, not a positive assertion requiring the
source to negate that proposition.

A sentence that only describes the brief's own purpose, organization,
analytical contrast, or what a later section will explain is `non_claim`;
it is not a factual assertion about the world.

Do not turn an ordinary geometric inference, a standard descriptive
gloss, or a monotonic consequence of a stated mechanism into a demand
for a verbatim source. A consequence is direct when no additional free
variable is needed; it requires a premise when an unstated input can
change the outcome. A supported inference still names the source IDs of
its premises, even when they do not use the target's exact wording. A
missing literal phrase by itself is not a missing premise. The
surrounding candidate words and case limits are context, not additional
proof.

Use `evidence_ids` for source units that actually support the decision.
`other_sources` is a search index for citation gaps only. If the missing
support appears there, name it in `gap_ids`; never count it as cited
support. IDs in `context.verified_calculations` identify calculations
already recomputed by the software. When the claim restates the verified
result under its stated inputs, that calculation supports the arithmetic;
the source need not print the derived number. The calculation is not a
source observation for any other part of the claim.
IDs in `context.verified_fact_ids` identify independently verified facts
from this brief. Use them only within their stated scope.

Check quantitative subject scope and temporal order when the item states
them. A result from one individual or group is not a result for another
population. A stated sequence needs source support for that sequence, not
merely for its operations. Separate focused calls may confirm these
checks. If wording contains unrelated concerns, name the decisive
obstacle in `reason`.

Flag `dependency` when the claim makes a quantitative prediction, a
quantitative direction, or sole dependence under fixed inputs. A
qualitative use of "proportional" as the name or description of an
apportionment procedure, without a quantitative prediction, is not a
dependency challenge. Flag `worked_result` for a particular predicted
effect of a hypothetical case. Leave `challenge` at `none` otherwise.

If the packet carries `contract_correction`, keep the semantic judgment
and fix the response keys or evidence references indicated.
