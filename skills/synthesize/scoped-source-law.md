Transcribe the explicit source law for the quantity being discussed.
Return null if the supplied evidence does not establish a quantitative
law. Otherwise return the right-hand expression only, with case-sensitive
variable identifiers and explicit arithmetic operators. Never return an
equation or a prose relation: move the determined quantity's meaning into
`variables` and return only its computable right-hand side. Name each
variable and the restrictions established by the source. Select the actual
source ID. Use an empty list when no checkable assumptions are stated.

For each assumption in `assumptions`, give a `role` and, when required,
an exact contiguous `quote`:
- `source_condition`: a restriction the cited source states; quote it.
- `definition`: a stipulated definition; no quote required.
- `physical_constraint`: an established physical or mathematical
  constraint; no quote required.
- `verified_intermediate`: a result already verified in this review;
  quote that verified text.
- `hypothetical`: a premise stated by the target or setup; quote it.
- `unestablished`: a restriction that has no support. Use this only when
  the restriction is genuinely absent; it stops formal counterexample
  search and sends the claim to semantic review.

Merely mentioning a variable does not establish a restriction on it.
If a contract correction is supplied, retain the law and rewrite the
invalid fields only.
