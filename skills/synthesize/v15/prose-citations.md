# Check measurement support for each explanatory step

For each candidate fact return `supports_measurement` only if it supplies
a measurement asserted by the step, at matching units, entity, role and
conditions. A verbatim caller hypothetical can support that same
hypothetical or conditional example, never an asserted experiment.
A fact need not independently prove the entire step to support its
measurement. When applicability is uncertain use `different_or_uncertain`.
Do not rewrite the explanation or manufacture a reference.
