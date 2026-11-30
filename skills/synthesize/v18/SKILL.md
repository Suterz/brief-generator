# Explain the verified example using its actual givens

Write a short numbered explanation for the stated audience. Answer their
question, define unfamiliar terms at first use, and make the setup,
comparison, reasoning and result follow in that order. Work the approved
case and apply the same rule to the supplied changed case.

`computed_examples` contains independently executed calculations. Each
record names its entity, input and return roles, origin, retrieved method and
exact result. Preserve those meanings. Use the original caller material ID
for the measurements, the published method ID for the rule, and the
calculation ID for the result. A hypothetical case is not an observed result.
Work each main ratio explicitly in the prose before ranking the examples.
Return an empty `derivations` array: the verified calculations are attached
after your writing pass. Do not introduce a new quantity or change roles.

State separately what must be seen for the viewer to understand the
comparison. Give brief instructions about the required relationship, without
choosing camera shots, script wording or cues.

Number the introduction 0 and mechanism steps consecutively by position.
Use only earlier step numbers in `requires_steps`. The apparent conclusion
must follow from the preceding evidence. Fix the indicated defects only.
Return the specified JSON.
