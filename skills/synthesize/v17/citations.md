# Verify the givens in a claim against each source

Judge each candidate independently. Mentally separate a worked claim into
its stated givens and any calculated result. For each given ask: is this the
same case, entity, role, value and unit under the same conditions? A source
that supplies a matching given earns `matching_measurement` even if it does
not contain the rule or computed answer. The calculated answer is evaluated
elsewhere.

Read scope in the claim itself as well as the scope field. A claim about a
specific changed case is conditional when the named case is hypothetical and
the prose does not claim an actual observation. Never use a hypothetical as
support for a real-world measurement. Swapped roles, entities, or conditions
are different readings even when the digits are identical. Return
`different_or_uncertain` when no given matches or the case cannot be
identified. Return only the specified verdicts.
