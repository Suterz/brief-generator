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

## Iteration 2 — live JSON repair compatibility

**Initial state.** The saved delimiter repair controls were
3/3 sufficient (pendulum, bookbinding and shadow). The full
delimiter benchmark is the separately preserved 19/20.

**Intervention and result.** `q8-json-repair-03593c2` changed
only the final serialization request on those three exact
single-brief selections. All **3/3** returned verified native
reasoning and schema-valid final objects. All edits were
independently sufficient: the pendulum ratio is under the
small-angle model, the bookbinding damage count is assigned
to test copies, and the three-meter shadow prediction is
conditional on the same sunlight angle and level ground.
No target echo, no incorrect binding, no cap hit, and no
additional model call. The previous 3/3 quality is preserved,
not improved by counting structure alone.

**Cost.** Delimiter 547.84s and 1,543 reasoning tokens across
three calls; JSON 511.46s and 1,220. Each schema-bearing prompt
was 106 input tokens larger. Peak JSON RSS 56.29 GiB,
device VRAM 23,498 MiB. No API spend. This small pilot
does not prove a general speed advantage.

**Next experiment.** Use role-specific JSON objects with two
grounded checks, a neutral summary, and findings. Derive clear
from the absence of findings after validation, not from an
independent terminal token that can contradict them. Retain
an explicit unresolved reason, exact applied source witnesses,
authorized excerpts, example results and controlling premises
or contrasts, full TARGET sentence for a material explanation,
and nonblocking binding observations. Existing Python
evidence and role checks remain independent of the grammar.
JSON is parsed directly; no intermediary delimiter or
model-based formatting pass.

The eight-call first-role comparison is preselected:
both historical acoustic application tasks, both projection
binding tasks, conditional versus flawed sorting explanations,
archive explanation deferral, and the previously contradictory
pendulum factual result. Identical full user packets and native
settings. Grade verified semantic sufficiency and newly
introduced errors separately from schema completion. Offline
conversion of seven previously valid role results reproduces
the original action data; negative controls preserve exact
authorization and prohibit unresolved results alongside edits.
The running pilot does not qualify the full role pipeline.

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

## Iteration 3 — four-role JSON screen and targeted revision

**Initial state.** Delimiter reference 19/20; JSON repair
compatibility 3/3. The eight matched role calls are a
diagnostic, not a clean benchmark.

**Results.** `q8-json-roles-30dc864`: **8/8 schema-valid finals
and verified native completions; only 3/8 strict role outcomes**.
The compact archive deferral and both sorting explanations
passed without changing scope. Five failed; one also involved
a genuine semantic miss:

| Role case | Earliest failure |
|---|---|
| Valid acoustics | Exact full result sentences and evidence were present, but `example.result[1]` and related dotted paths were not canonical. A narrow offline dot alias maps only an exact known loc, recovering this case without inference. |
| Flawed acoustics | Noncanonical locations and an unsafe proposed CLEAR. It treats the source's general brightness relationship as fixing energy in this particular example, despite absent relative amplitudes. Normalizing IDs would not fix the semantic decision. |
| Flawed projection | The correct fact attachment is present; another proposal names a whole step instead of a specific sentence, and another adds a separate term attachment not represented in the citation map. Do not guess either target. |
| Valid projection | Both reasoning summaries are sound, but the check records contain free-text ranges rather than unique claim locations. |
| Flawed pendulums | The earlier conflicting terminal CLEAR is gone. A sufficient repair was proposed, but its witness quotes the brief's false assertion instead of the authorized source. |

**Cost.** 8,066.19s (2h14m26s) and 28,966 reasoning tokens
versus 8,220.18s (2h17m00s) and 31,298 for the same delimiter
task slots. JSON peak process RSS 58.25 GiB, device VRAM
23,844 MiB. No API spend. The schema is structurally compatible;
semantic and identity regressions block rollout.

**Next intervention.** Hold the passing compact tasks and
test only the five failures. Provide the canonical claim IDs
and make `source_quote` explicitly name the cited excerpt's
quote, never the brief's claim. Accept dotted aliases only
for exact known example/transfer locations; never guess from
paragraphs or ranges. Test an additional, separately identified
**case input witness** on the acoustic pair: a claimed fixed
determinant must quote the specific supplied condition; a
generic source relation cannot stand in for an example input.
If absent, require a counterexample within the actual assumptions.
This change addresses the observed false accept directly, rather
than assuming an effect of serialization alone. Same weights,
settings, full user packets and evidence. No expansion or holdouts.

## Iteration 4 — exact role identity recovered; application contract still fails

**Initial state.** The first eight-call role screen was 3/8
strict (4/8 if exact dotted aliases are accepted offline).
The five-call retest addresses the remaining raw failures;
the passing compact results are not rerun or relabeled.

**Results.** `q8-json-role-retest-145ae1d`: all five requests
verified native reasoning and schema-valid JSON. **3/5 strict**
on these five, up from 0/5 raw. Both projection roles now pass:
exactly the two required bindings on the flawed version, and
no unnecessary additions on valid projection. The pendulum
factual role now quotes the actual authorized source and gives
a sufficient correction. Combined with the unchanged compact
roles this is a diagnostic **6/8**, not an end-to-end result.

Both acoustic applications remain blocked. The valid version
correctly explains the supplied amplitude condition, but omits
the optional `case_quote` field and uses `"None."` in the
unresolved text field. The flawed version also omits
`case_quote` and again declares clear: it treats the presence
of higher frequencies as sufficient rather than verifying
their audible strength. The structural validator correctly
holds both, and the flawed result remains a genuine
judgment error as well. More instructions about an optional
field did not make it an effective proof obligation.

**Cost.** Five calls cost 7,050.88s (1h57m31s) and
26,309 reasoning tokens; the previous same five took
5,528.82s (1h32m09s) and 19,223. Minimum extra headroom
2,992 tokens, peak RSS 58.04 GiB, device VRAM 23,726 MiB.
No cap, timeout, truncation or API spend.

**Next.** Change the application record shape, not just
its wording. Require an explicit supported decision and a
case-quote field on each reported result. A supported
worked example needs a literal case-input witness; an
unsupported one needs a contrast and an actual material
finding at that exact location (or an explicit unresolved
case). Never accept a free-form “None.” as unresolved
evidence: use an optional array of unresolved reasons,
empty for none. Test only the acoustic pair with the same
packet, model and serving settings. This addresses an
optional-schema omission and checks consistency between
per-result evidence and final findings; it does not prove
a quote is semantically sufficient. Independently verify
that the flawed input is identified as missing amplitude,
and its valid twin passes. Do not transfer or open
either holdout on another failed application result.

## Iteration 5 — mandatory premise record catches amplitude, but valid twin caps

**Initial state.** Both retested acoustic calls were unverified;
the flawed worked example was also incorrectly accepted in text.

**Intervention and result.** `q8-json-required-premise-de1cfe5`:
**1/2 strict**, an improvement from 0/2. The flawed example
correctly identifies the unspecified relative amplitudes with a
counterexample consistent with the stated frequencies and proposes
a sufficient amplitude-conditional repair. Its result status and
finding agree. The valid twin generated correct schema-valid
content and quotes the fixed amplitude condition, but hit exactly
12,000 reasoning tokens. It remains unverified; a correct-looking
final cannot erase the cap. No new semantic false rejection.

**Cost.** 4,819.98s (1h20m20s) and 17,603 reasoning tokens.
Flawed pair member used 5,603 reasoning tokens and completed
naturally. Valid needed 12,000 before the forced close; its
actual prompt matched preflight with 2,928 tokens of reserved
headroom, so the cap was not a context failure. Peak process
RSS 57.82 GiB, VRAM 23,692 MiB. No API spend.

**Failure analysis and next intervention.** The valid trace
repeatedly drafted and rechecked the JSON target echoes and
optional transfer proof records after locating the correct
premises. Do not prescribe more reasoning tokens for repetitive
serialization. Change the record layout instead: Python supplies
the exact required worked-result sentences once, then a closed
JSON map keyed by their known IDs binds the model's support
decisions, premise witnesses and contrasts. Do not have the
model rewrite the target sentences into JSON. The parser checks
every required key; the model still sees and evaluates the full
transfer and may report any material defect there. When only
a transfer is present, its answer locations supply the proof
targets. Compare both acoustic variants under this smaller
contract with unchanged runtime and budgets before any full run.

## Iteration 6 — keyed application proofs remove the reasoning cap

`q8-json-keyed-62f4f2f`, same acoustic pair: **2/2 schema-valid,
2/2 naturally completed, 1/2 strict on the original parser**.
Independent review found both judgments correct. The valid brief
states appreciable upper-harmonic amplitude. The flawed brief
does not, and the answer contrasts weak and strong upper harmonics
at the same listed frequencies and supplies a conditional repair.

The flawed answer failed structural verification: its literal
case-input witness spans two consecutive sentences in the same
assumptions field. After fixing that, its counterexample was
already present in the evidence check at the exact same location.
Offline replay accepts these two verifiable presentations without
editing the saved output or accepting a contrast from any other
location. **2/2 offline strict**; the original live score stays 1/2.

The pair took **3,235.32s (53m55s)** and **11,412 reasoning
tokens** (5,306 valid / 6,106 flawed), against 4,819.98s and
17,603 tokens for the preceding pair. Peak process RSS 57.64 GiB,
VRAM 23,694 MiB, no API spend. No caps or semantic regressions
on this pair.

**Next:** Run the frozen fresh pendulum negative through the
integrated native-JSON pipeline. Expect all applicable roles to
verify, adjudication to preserve the necessary small-angle
qualification, and any competing replacements to consolidate
into one sufficient edit per target. Judge the answer separately
from runtime and response-schema validation. This smoke does not
count toward a clean 20-case benchmark.

## Iteration 7 — integrated pendulum smoke exposes role-contract failures

`q8-json-gate-smoke-11fde48`: **4/4 native completions and
schema-valid finals; 0/4 strict roles; 0/1 end-to-end**. No
adjudication or repair selection ran because the case was
incomplete. The full-brief packet was identical for the four
roles and to its archived delimiter counterpart.

- Recorded facts found the right defect with its exact authorized
  witness and sufficient replacement, but also emitted the
  placeholder `"unresolved"` as an unresolved reason.
- Explanations used `"None."` as its unresolved reason and issued
  a finding in the application role's example location.
- Applications found the right missing condition and gave a
  sufficient replacement. Its result said `supported: false` but
  omitted the required semantic contrast. A contrast elsewhere
  predicted what would happen if small swings were stipulated;
  it did not show how an admissible different release changes the
  prediction at the result location.
- Bindings diagnosed the scope error correctly but put it in a
  citation addition using the excerpt already authorized at that
  location. The validator correctly rejected the action.

Model time **3,173.91s (52m54s)**, **11,078 reasoning tokens**,
minimum extra context reserve **8,064 tokens**, peak RSS
**57.20 GiB**, peak VRAM **23,600 MiB**, no API spend. None
hit a cap, timeout, or truncation. The delimiter smoke counterpart
also failed end-to-end due to the factual `CLEAR` conflict, but
its other three primary roles verified.

**Next intervention.** Retain the full input and role coverage.
Use a required zero-or-one unresolved array, make a result's
contrast field explicit, and use the exact non-application
claim IDs in the explanation material-finding schema. The
binding role still evaluates the complete brief; a closed
empty findings list is possible only when no retained excerpt
is unbound at any claim. An already bound witness cannot be a
citation addition. Rerun this smoke unchanged in model, packet,
and budgets. Advance only if each role verifies and the actual
final repair preserves the small-angle comparison.

## Iteration 8 — integrated pendulum smoke passes

`q8-json-gate-retest-37d9bf9`: **4/4 primary roles, 1/1 selective
adjudication, 1/1 repair selection, 1/1 independently sufficient
end-to-end repair**. All six calls completed with native reasoning,
matching preflight and valid JSON. Each received the same complete
original user packet. Adjudication tested two proposed corrections
to the same result and retained the necessary change; selection
consolidated them into one edit at `example/result[0]`.

Independent grade: the result now conditions the factor of two on
small swings under the same local gravity, retaining the
square-root-of-length relationship and removing the claim that the
ratio holds regardless of release angle. The unchanged scenario
reports no angle. No other text edit or binding addition was
proposed. The original smoke failure and both candidate wordings
remain preserved.

Primary calls took **2,286.71s** and **7,353 reasoning tokens**,
versus **3,173.91s** and **11,078 tokens** for the failed primary
calls. With adjudication and selection, the successful run took
**2,579.57s (42m 59.57s)** and **7,930 tokens**. Minimum extra context
reserve **8,014 tokens**; peak RSS **57.22 GiB**, peak VRAM
**23,624 MiB**; no API spend. No cap, truncation or retry.
Offline tests passed **153/153**. All ten archived actionable
explanation and binding findings checked against the new role
boundaries remain representable.

**Next gate:** `q8-json-20-37d9bf9` reruns all 20 cases from
scratch with the exact smoke-tested code and no reuse of model
outputs. The original 4 historical + 8 compact + 8 fresh
inventories and all 66 primary user packets are unchanged.
Record disposition separately from final repair sufficiency.
In particular, citation-only negatives must retain the accurate
teaching text and receive all required bindings, and valid controls
must have no unnecessary edits. The 40-case gate requires a clean
20/20, and the 35-case gate requires a clean 40/40.
