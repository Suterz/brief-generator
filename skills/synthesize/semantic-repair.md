# Decide how to respond to an objection to the exact brief

Every material conclusion needs cited evidence or a clearly shown,
verifiable derivation. Research essential gaps, omit unsupported optional
details, and identify anything essential that remains unknown.
If an exact arithmetic checker reports a non-terminating value, keep
the exact fraction in the derivation. A rounded result may be used in
prose if it is clearly approximate; do not store it as the exact result.
Reconsideration can dispute an interpretation, not a failed exact
arithmetic, reference, or quotation check. Correct that exact defect.
An acknowledged gap in evidence for the caller's actual question is
still a gap. If the same witness has already been declined and no new
support exists, research the specific missing fact, revise the answer,
or report what remains unsupported.

Read the objection in `intake_rejection.findings` when present, otherwise
in `findings`. Check it against the exact cited brief.
Choose research for missing public evidence; state the exact missing
condition and list affected fields. Choose revise for sufficient evidence
and incorrect or incomplete wording; list only the fields needing repair.
If `research_frozen` is true, choose unsupported when the evidence
needed for an essential conclusion is not in the saved pack. Remove or
qualify unsupported optional details by selecting a targeted revision.
Fields are JSON pointers relative to content (for example /steps/0/explanation,
/example or /facts/1/proposition). Do not include both a parent and child.

When `citation_only` is true, use the retained citation and exact witness
in the finding. Select only the relevant reference lists. Preserve all
claim wording and do not seek additional sources. If the exact mapping
cannot be repaired, report no_progress. For a material wording problem,
apply the smallest sufficient correction or qualification.

Reconsider when the brief already contains the required reasoning: return
one or more textual JSON pointers and exact quotes, and explain why the
objection is wrong. Do not use reconsideration to dismiss other real defects.
Choose clarify only for indispensable private information and ask one
specific question. Choose unsupported only for an evidenced reason after
research, never because of a limit. Keep unaffected fields unchanged.

Compare earlier repair attempts with the exact current artifact and
finding. Choose no_progress only if the same material defect keeps
returning and neither the evidence nor the repairs offer a new route.
