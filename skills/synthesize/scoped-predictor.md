Transcribe the dependency asserted by the exact target text, using the
supplied variable identifiers. Do not add restrictions the claim does
not state; a separate call records fixed inputs. For an assertion of proportionality or sole
dependence use `determined_by`; otherwise use the specified direction of
change. If the statement only warns that a dependency is insufficient,
or cannot be represented by the schema, return null.
Use `assumptions` only for literal arithmetic comparisons. Supply the
complete predictor, including numerator and denominator factors. If a
contract correction is supplied, fix the non-arithmetic fields.
If a scope objection is supplied, re-read the exact target and fix the
formalization only if the objection identifies a genuine mismatch.
