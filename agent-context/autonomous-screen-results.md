# Autonomous workflow screen: receipts and targeted follow-up

`autonomous-1f2a835/screen` completed 11/11 cases without withholding.
The initial reviewer matched 5/11 labels and accepted all five flawed
variants unchanged. That is four material misses and one missed
citation repair. The only case to enter repair was the valid topic
05 variant. It used two repair tickets and received a fresh acceptance,
but the separate final audit could not verify its source anchors.

| Stage | Calls | Prompt tokens | Completion tokens | Call seconds |
| --- | ---: | ---: | ---: | ---: |
| Initial review | 170 | 369,120 | 67,431 | 9,493 |
| Repair and re-review | 30 | 79,889 | 10,612 | 1,702 |
| Final audit | 86 | 165,403 | 38,890 | 5,265 |

The final result was 0/11 verified clear and correct, not 11 proven
factual failures. Four releases retained the exact known material
defect. Topic 28's released flawed brief retained its citation defect
and the final audit independently located it. The audit flagged a
second citation gap on valid 02, but its stated supporting passage
`d1-1-1` is explicitly authorized for `steps/3[0]` in the saved packet.
That flag was an audit error, not a second independently confirmed
citation flaw. The other five positive releases were unresolved: their
audit replies included paraphrases, stitched quotations, or computed
values absent from the purported excerpt. All API responses met the
JSON schema; those are witness and semantic failures after parsing.

## Follow-up

Run a targeted workflow trial with the existing scoped profile in
place of the educational first-pass/re-review profile. This tests a
different candidate loop without adding a reviewer call or changing
the educational outcome criteria. Prior scoped receipts caught some
material cases the last educational run missed (the DC focused 01
repeat and the 749316d 05 and 16 cases), but it has also over-rejected
positive controls. Do not infer reliability from that partial record.

The final audit uses deterministic source fragment IDs and original
offsets in place of model-recopied quotations. Python restricts
selection to the claim's authorized fragments and keeps a citation
objection unresolved if it names no retained uncited source. A valid
ID is a source anchor, not proof that the model's semantic inference
is correct. Independently scored frozen defects cannot be cleared by
returning them unchanged.

**Prediction:** On the five unresolved flawed variants, scoped should
send more than zero into repair, and at least one material originally
missed case should converge and be verified within three tickets.
The comparison measures actual repair progress, not the number of
findings. A targeted pass is not qualification: it must be followed
by a fresh 35-bundle run, including positives, and the unopened sealed
validation set. No positive is repeated in this targeted trial, and
no benchmark, legacy result, or historical prompt is overwritten.
