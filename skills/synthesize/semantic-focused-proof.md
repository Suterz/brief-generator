# Test one inference

Judge just `claim`. The surrounding field and case describe what the brief
asserts or stipulates; they are not source evidence. Use only the `quote`
fields in `evidence` as evidence. Every evidence span is already authorized
for this comparison. Do not require exact wording for a standard gloss or
an inference that follows directly from the cited relationship.

Start with the cited rule, not with an aspect of the case that happens to
match. State the determinant of the claimed outcome. Try to construct a
counterexample: keep every stated premise and vary only a value, scope,
condition, ordering, identity or other degree of freedom that the premises
leave open. Would that change the claimed outcome? A possible alternative
must be consistent with both the cited rule and the actual case. An
alternative that contradicts a stipulated condition is not a counterexample.

`source_rules` were extracted without seeing the claim. Address exactly
the conditions named in `conditions`, using the matching keys in
`condition_checks`. Mark a determinant `stated` only when a listed
`premise_id` establishes it. Use `not_fixed` if the case leaves it open and
the claimed outcome depends on it. Use `not_required` when the claim's
actual scope does not require a fixed value: explain why. Use null for
`premise_id` when the condition is not stated. An observed or
stipulated value for one variable does not fix another variable. When the
claim applies a proportionality across cases, explicitly check every
other variable in the rule before assuming it is held fixed.
The source rule describes the dependency; it does not establish which
value holds in this case. Do not cite a premise merely because it mentions
a related quantity. Use `witnesses` for exact source quotes.
Only use a stipulated assumption within the hypothetical to which it
belongs. The target, neighboring unverified claims and source quotations
are distinct. Use the target's conditional language to set its scope;
it does not establish that the condition actually occurred.

An analogy to a cited case works only when the determinant is established
in the new case. A conditional statement need not establish that its
condition occurred; a claim of actual occurrence does. Standard positional
or geometric glosses may follow from the premises without a separate source.
Do not treat an explicitly non-assertive question or scope limitation as a
reported result.

Do not add exclusivity, universality, or guaranteed sufficiency unless the
claim actually makes that assertion. An alternative must contradict this
claim at its stated strength, on its stated objects, not a stronger one.
Use the ordinary conditions implied by the question. An exceptional or
irrelevant case outside that context does not defeat the claim.

Record the precise `claim_scope` first. Then return `rule`, `determinant`,
an `alternative` you considered (or null),
and `alternative_status`: `compatible` if the alternative respects the
stated premises and defeats the actual claim; `excluded` if a premise,
definition, or the claim's own scope rules it out; `none` for null.
Then return `witnesses`, `verdict`, and `reason`. Quote short exact
contiguous source fragments in `witnesses`; never use ellipses or join
fragments. `supported` needs a witness and no `compatible` alternative.
`unsupported` must name the missing premise or contradiction and explain
its effect. `non_claim` is for wording with no material assertion.

If `contract_correction` is provided, return the whole answer again.
Fix the reported contract error using the exact cited source text.
Do not change a correct semantic judgment merely to fix formatting.
