# Q8 JSON migration

## Iteration 1 — offline repair contract

**Initial state.** The current single-brief clean 20-case run
(`654c29c`) is the unmodified delimiter reference. It must finish
and be independently graded before the live JSON pilot. The
40-case and 35-case gates are held even if the delimiter run
passes. Both independent holdouts remain sealed.

**Problem.** The prompt already knows the one brief and the
one literal repair target, so a delimiter separator, locator
echo, or case ID adds no educational evidence. Repeated format
issues have blocked otherwise adequate repairs. The parser
must still reject an unverified answer, a wrong or ambiguous
target, a locator instead of teaching text, or an unsupported
final claim.

**Verified runtime evidence.** The exact installed Tandem build
previously returned schema-valid JSON and separate native reasoning
in eight archived IQ2 requests. The current Q8 template uses
its DeepSeek V4.1 specialization, which builds a free-form
reasoning segment followed by schema-constrained final JSON.
The checked server source passes `/apply-template` through
the same chat-parameter parser as generation. Preflight now
renders with the exact schema-bearing request, checks the
native `<think>` prefix and effort marker, and reserves the
unchanged 13,800-token completion budget. Do not treat an
unconstrained render as capacity evidence for a schema-bearing
request. This support does not imply Q8 semantic equivalence.

**Change.** Use one small schema at the repair selector:
`action`, `justification`, and `replacement` only for an edit.
Python binds the already known identity and target, rejects
duplicate JSON keys, unexpected metadata, incompatible fields,
blank rationale, and locator-only replacements. Existing
verification of input, reasoning/cap status, and valid
completion stays separate. Evidence and repair quality must
still be independently graded; schema validity alone is not a
correct verdict. No formatter call.

**Offline results and cost.** All 147 tests pass. The three
saved sufficient single-brief edits (pendulum, bookbinding,
shadow, `q8-final-contracts-911aa4d`) map to identical
internal repair proposals through the JSON adapter. Same
original full user messages and options byte for byte.
Only the output instructions differ. Negative cases cover
locator-only text, unresolved output with a replacement,
extra target data, unverified execution, and duplicate keys.
No GPU use or API expenditure; no changes to old receipts.

**Next.** After grading the running delimiter reference,
repeat only the three matched repair selections via
`response_format: json_schema`, with Q8, 24,576 context,
native effort 50, 12,000 reasoning and 13,800 completion,
same temperature/seed, and the actual schema in preflight.
Require all three to complete, bind to the original single
target and remain independently sufficient. Compare prompt,
reasoning/output lengths and model time against saved
delimiter calls. No policy, role or wider benchmark changes
occur in this pilot.

## Delimiter baseline completed — `q8-single-20-654c29c`

**Initial state and intervention.** The previous single-brief
run was 18/20 strict. This clean repeat accepted combined
evidence/scope fields and let Python bind the one predetermined
repair target. The live job used the frozen `654c29c` parser;
the later offline locator guard did not change that job.

**Results.** **19/20 strict** (historical 4/4, compact 8/8,
fresh 7/8). All ten valid briefs were accepted. All ten genuine
defects were detected; nine defective briefs completed verified,
sufficient final repairs. No unsafe acceptance or substantive
false rejection. Both former compact formatting failures passed.
The one new incomplete was `fresh/dev-04`, flawed pendulums.
The application role gave a sufficient small-angle correction.
The factual role also correctly wrote `CONTRADICTED` for the
unqualified period claim, but appended `CLEAR` for the true
supporting fact about small angles and bob mass. The parser
correctly refused a role-level contradiction plus CLEAR. The
content does not lose the real defect, but a contradictory
terminal interface cannot be accepted retroactively. In the
JSON design, a local evidence check is not a second disposition.

**Cost.** 76/76 requests completed with reported native reasoning
(173,548 reasoning tokens, range 138–8,720; no caps).
Model-call time 46,201.23 seconds (**12h50m01s**):
historical 5h33m19s, compact 3h17m34s, fresh 3h59m09s.
Minimum context reserve 3,372 tokens. Peak process RSS
58.39 GiB, device VRAM 23,880 MiB. Zero API spend.

**Next.** Preserve the 19/20 delimiter result unchanged;
both expansion gates remain closed. Run the precommitted
three-call JSON repair comparison. This isolates format
and runtime compatibility without changing the model,
semantic instructions, source evidence or adjudication rule.
