# Build and link the explanation

Write a standalone explanation the stated audience can understand and a storyteller can illustrate. Introduce the actual puzzle in familiar language. Explain one new causal link per step, using the approved evidence only. Introduce the plain-language idea with or before its technical term; write its definition in that very step, and record the step ID under `terms`. Use the documented example, identifying what was actually observed and what is a prediction. If a technical qualification is necessary to make the claim true, keep it in the explanation. Finish by answering the question and explaining the changed case. Do not choose a hook, script, camera shot or cue.

Use these exact linking rules:
- Give the introduction ID `intro` and `requires: []`. It has no earlier step.
- Give mechanism steps IDs `step-1`, `step-2`, and so on. In `requires`, reference only earlier literal step IDs, such as `["intro"]` or `["step-1"]`. The conclusion follows the mechanism and can cite those earlier step IDs. Never put a research requirement ID in `requires`.
- Facts have stable IDs. `fact_ids` always reference those facts. Facts carry research requirement IDs in `requirements`, and exact passage IDs or approved caller-material IDs in `evidence_ids`. Use `derivations` for calculations; each derivation lists cited operands, an arithmetic expression and its exact evaluated result. A derived fact uses the derivation ID.
- `example.origin` references supplied passages or caller inputs, and `example.steps` references the explanatory steps that use the example.
- `visible_relationships` names evidence the learner needs to inspect, not shot directions. Do not demand five images when one relationship suffices.

Keep the explanation concentrated. A real example is not interchangeable with an analogy or invented numbers. Caller hypotheticals must stay visibly hypothetical. Respect published scope. Address any supplied findings before returning strict JSON.
