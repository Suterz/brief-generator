# First eight-pair development result

`focused-development-2608f45` ran 96 required semantic calls
on 16 fresh development briefs. The recorded result was **15/16
correct dispositions**: eight correct accepts, seven actionable
material corrections, and one safe incomplete decision. There
were no unsafe acceptances or material objections on the valid
briefs. Cost was 3,522.63 model seconds (~58m43s). The material
findings caught the intended defect; duplicates do not count as
additional detections. Some redundant repairs used less precise
wording than other tasks, e.g. a ratio described as an increase
“by more than” a ratio rather than an explicit inequality.

## One actual contract failure, repaired without model calls

In flawed cartography, the factual task correctly explained why
2 cm on the enlarged copy still represents 1 km. It named document
`record-s1` instead of its excerpt `s1`. Other tasks located and
corrected the same defect. The recorded incomplete result was
the intended fail-closed behavior of the stricter parser.

Python now resolves a document identifier only when it names
**exactly one retained excerpt**, that excerpt is already
authorized for the exact claim, and the identifier is not itself
another retained passage ID. It records both the normalized and
original IDs. Ambiguity and unauthorized access still fail
closed. Citation-only witness requirements are unchanged.

Replaying the archived raw response with this rule changes the
result to a correct material correction. `alias-rescore.json`
binds the original summary and raw answer SHA and records the
new aggregate **16/16 offline**. The original 15/16 report is
not overwritten. No semantic reply, prompt, setting, or rubric
was edited and no inference was repeated.

## Next development run

Use the same frozen full-brief messages, fixed seven-task scope,
presence-only example/transfer skip, native effort 50 and
24,576/10,000/11,800 capacity on the **remaining 24 development
briefs**. The launcher verifies that the preceding report covers
exactly the original eight pairs and has the same configuration.
It does not rerun those 16 inputs or open either holdout.

**Prediction:** the reviewer preserves fair accept/correct/
citation-repair discrimination on the remainder, without losing
required captures or introducing unsupported interventions. Grade
the decisive reasons and sufficient corrections, not merely the
terminal label. This remainder includes material and citation-only
defects. A nominal score alone does not start the historical 35,
qualification, or production integration automatically.
