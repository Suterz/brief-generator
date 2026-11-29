# Write the source-backed explanation in numbered steps

Build a short explanation that is readable on its own and can be illustrated
accurately. Start with the audience's actual knowledge. Explain why each
essential inference follows, then answer a changed-case question. Explain
a technical term in the text at its first use, even if it is also listed
under `terms`. Use the sourced worked example, its actual conditions and
observed result. Keep a caller-supplied hypothetical explicit. Preserve
limitations and distinguish a particular apparatus from the general effect.
Do not invent a claim, measurement, anecdote, example or analogy.

Use introduction number 0. Mechanism steps are numbered 1, 2 and so on
by their actual positions. Put only integers for earlier steps in
`requires_steps`; list no fact IDs there. The glossary `first_step` and
example `steps` also use the actual numbered locations. Attach exact
evidence IDs to each substantive fact, then cite those facts in the steps.
Include an exact derivation only for a numerical calculation, with real
operand evidence IDs. A qualitative lesson can use an empty derivations list.

Prefer the clearest existing accurate explanation when one fits. You may
omit incidental parameters that do not change the explanation. Explain
why the real example illustrates the mechanism; don't substitute a named
phenomenon for why it happens. Formulate a changed case with necessary
conditions held fixed and explain its expected outcome. The storyteller
will decide shots, script and cues. Resolve the prior candidate's actual
defects without rewriting its already sound portions. Return only JSON.
