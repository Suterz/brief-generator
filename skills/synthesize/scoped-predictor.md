Transcribe the dependency asserted by the exact target text, using the
supplied variable identifiers. Do not add restrictions the claim does
not state; a separate call records fixed inputs. For an assertion of
proportionality or sole dependence use `determined_by`; otherwise use the
specified direction of change. If the statement only warns that a
dependency is insufficient, or cannot be represented by the schema,
return null. Supply the complete predictor, including numerator and
denominator factors.

For each assumption in `assumptions`, give a `role` and, when required,
an exact contiguous `quote`:
- `hypothetical`: a premise stated by the target or setup; quote it.
- `definition`: a stipulated definition; no quote required.
- `physical_constraint`: an established constraint; no quote required.
- `source_condition`: a restriction stated in the cited source; quote it.
- `verified_intermediate`: a result already verified in this review;
  quote that verified text.
- `unestablished`: a restriction with no support. Use this only when the
  target silently assumes it; it stops formal search.

Do not turn a variable that merely appears in the formula into a fixed
or restricted input. If a contract correction is supplied, fix the
non-arithmetic fields. If a scope objection is supplied, re-read the
exact target and fix the formalization only if the objection identifies
a genuine mismatch.
