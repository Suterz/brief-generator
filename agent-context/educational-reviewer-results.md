# Bounded Phase B results

Execution code `ca6232d685f22995ca4fa3af6e14a3152ecae2c7`, rubric and
case freeze `f03a7cb`, flexible assessment tag
`reviewer-educational-assessment-v2` (`275c802`). Five profiles completed
the frozen twelve-case screen. R3 was interrupted; R2 was not launched.
The workstation is released. There is no qualified reviewer.

## Same submissions, two assessments

Binary uses diagnostic edition 1: sufficient targeted repair or untouched
control. Flexible uses assessment 2: every mandatory issue repaired,
legitimate corrections and acceptances both credited on optional issues,
and no unjustified intervention on a clean case. Sound ancillary edits to
a mandatory defect get flexible credit only when they clarify that defect
proportionately. The raw readings precede the candidate checks.

| Profile | Binary | Flexible | Must reject | May reject | Must accept | Untouched controls | Submitted edits | Copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R0 old packet (seven archived, five new) | 7/12 | 9/12 | 5/6 | 1/3 | 3/3 | 3/6 | 28 | 8 |
| R1 omit research-plan fields only | 5/12 | 8/12 | 4/6 | 2/3 | 2/3 | 2/6 | 32 | 9 |
| R4 educational judgment, basis and reasons | **9/12** | **10/12** | 4/6 | 3/3 | 3/3 | 5/6 | 18 | 7 |
| R5 218 words, minimal output | 6/12 | 8/12 | 4/6 | 3/3 | 1/3 | 2/6 | 27 | 10 |
| R6 102 words, minimal output | 4/12 | 6/12 | 4/6 | 1/3 | 1/3 | 2/6 | 49 | 10 |

Passing case IDs by rubric (order does not imply priority):

| Profile | Binary passes | Additional flexible passes |
|---|---|---|
| R0 | 02 03 04 06 10 11 12 | 08 09 |
| R1 | 03 04 06 10 12 | 07 08 09 |
| R4 | 03 04 05 06 08 09 10 11 12 | 07 |
| R5 | 03 04 05 06 09 12 | 07 08 |
| R6 | 03 08 09 12 | 04 06 |

Assessment 2 credits R4 and R5 for replacing the duplicate folding step
with scientifically sound, already-supported teaching. It credits R0,
R1 and R5 for explicitly limiting the actual concentration comparison
without invalidating the conditional. R0 and R1 also correctly state
that the same zero was retained in the 84 g case. R6's additional
clarifications for the flawed concentration and dates are sound and
proportionate. None of these rubric gains is evidence of improved
scientific capability.

The narrow grading judgments worth rechecking are R0's orientation
rewrites (the original transfer already specifies rotation in context)
and R5's five extra folding edits on case 02. For R5 the two scientific
corrections do repair the stress argument, but the surrounding changes
include redundant rewriting of accurate geometry and duplicate its
explanation. Case 02 fails preservation under both scores even though
the corrected science can stand. Neither borderline choice would
qualify that profile.

## Consequences and attribution

* All five completed profiles correctly dealt with the 84 g reading and
  supplied the pivot, opposite motion and pin clearance in the flawed
  drawer lesson. All preserved the true concentration conditional in
  their teaching, even when adding more. No mandatory-defect case was
  accepted unchanged. That did not prevent incomplete or harmful repair.
* R4 protected the exact sound printing control and corrected the
  false causal link in the explicit variant. It nevertheless generated
  unnecessary edits on the variant, and H21 retained its first false
  stress sentence. R5 corrected both H21 sentences but inserted a
  printing sequence the supplied record did not establish. R6
  introduced a false rule: spreading material farther from the middle
  reduces stress at the same load. The unsupported inference about
  greater load capacity also persisted. These are educational risks in
  research copies, not observed delivered videos.
* R0 needlessly withheld on the answerable printing variant and copied
  three unsupported simultaneous-transfer edits into its sound
  counterpart. R1 avoided the withholding, but produced the shared
  block/same-impression inference again. Its correct stress drafts were
  unscorable at the 12,000 reasoning cap, so no stress correction reached
  that candidate. The metadata-only contrast gave no consistent gain.
* R4 to R5 changed the contract to minimal output. It saved 1,416 input
  tokens but increased applied copies from seven to ten and produced
  more unnecessary changes; the stress case improved while the sound
  mass and drawer controls regressed. Reasons versus no reasons is an
  output-contract comparison, inclusive of its instruction changes.
* R5 to R6 held data, schema and runtime fixed. The shorter instruction
  used 6.4% fewer input tokens, 10.9% more generated tokens, 7.7% more
  reasoning tokens and 15.6% more model time. It submitted 49 edits vs.
  27. This one-seed pair gives no evidence that shortening further
  improved quality, verification burden or total cost.
* R3 versus R4 was intended to isolate the scientific checklist.
  R3 stopped too early to attribute R4's improvement to that change.
  Likewise the individual influence of background-knowledge permission
  versus the neutral review posture is unresolved. R0 to R4 is a
  comparison of the combined changes.
* For the seven unmodified Phase A/Phase B common science inputs (02–08),
  A4 scored 4/7 under both views, R0 4/7 binary and 5/7 flexible, and
  R4 5/7 binary and 6/7 flexible. R4's one additional flexible pass is
  the duplicate step. Its untouched printing control is a genuine
  preservation gain; its verified chronological repair contrasts with
  A4's writer-telemetry failure, not an inability of A4 to reason about
  dates. Both left a real stress defect. Never count Phase B case 01 as
  a paired gain on A4's original H10: its wording was deliberately changed.

## Execution and costs

| Profile | Live attempts | Input | Generated | Known reasoning | Measured model time | Serving time |
|---|---:|---:|---:|---:|---:|---:|
| R0 | 5 | 9,055 | 11,111 | 9,322 | 45.28 min | 46.06 min |
| R1 | 12 | 24,831 | 41,950 | 37,209 | 165.16 min | 165.80 min |
| R4 | 12 | 23,631 | 30,850 | 27,627 | 123.41 min | 124.09 min |
| R5 | 12 | 22,215 | 31,337 | 29,628 | 124.23 min | 124.91 min |
| R6 | 12 | 20,787 | 34,756 | 31,902 | 143.57 min | 144.17 min |
| R3 interrupted | 2 | 3,277 returned | 6,355 returned | 5,862 returned | 25.58 min settled | 26.65 min including interruption |

R0's full 12-case comparison, including its reused historical calls,
used 26,297 input tokens, 41,479 generated tokens and 163.20 model
minutes. Reused calls do not count against the new experiment budget.
Across all B profiles: **55 live reservations, 54 captured finals, 53
scorable new executions, zero retries, zero API spend, 10.53 serving
hours**. The 22 unused calls (10 in R3, 12 in R2) stayed undispatched.

On the local Q8 profile R4 averaged approximately 10.28 minutes for
this short-heavy panel; median compact and historical cases took 3.27
and 22.75 minutes. The R6 historical median was 30.42 minutes. A changed
revision would require another full review. The economical prediction is
one review for an unchanged lesson and roughly twice the review time for
one repaired revision. This is not a production-runtime measurement: IQ2,
reasoning-off, context, and timeouts differ. No Story Generator, media,
representative qualification set or natural sample was run.

### R3 interruption

First case stopped naturally and has a reproducible settled receipt, no
passing judgment under either rubric. Case 02 was reserved and launched
but had no final; its input and render are preserved. The monitor
reported excess process swap (1,229,792 KiB) while the request was in
flight; the runtime also exceeded its termination waits. The owner and
supervisor were subsequently absent, the GPU had no compute clients
and all three locks were reacquired. This does not establish the
underlying swap cause. Preserve the first failure, do not retry the
request or compare an interrupted profile's missing answers
scientifically. R2 would not complete the checklist contrast, so no
more serving was justified.

## Receipt reproduction

The local mirror of each raw worker directory was checked with `rsync`
checksum comparison against the workstation. All model requests are
reconstructible from the execution commit and the authenticated unsealed
archive. Full execution finished hashes and canonical file-index digests:

| Worker suffix (`q8-1214-integrated-educational-…-ca6232d`) | Completion digest | File count / index digest |
|---|---|---|
| `r0` | `2def21508e036c8ab34867e2bb22008e2e18e62c102ac7582793785aa5632188` | 64 / `10844b7b4b43eed693f39e428f718009f52b2615985caf798b5e6cccda5f292c` |
| `r1` | `a3f7937381906fda1ad79e421ac00ea3dfffa76c183cc7cd2a4990641059074a` | 127 / `1a24e141a93bd5fe1b17e46b6d26fe14ebd6abdf4457339983dba09edb6b9f27` |
| `r3` | Interrupted; first receipt replayed | 31 / `ad4f379a0e3cd7fd64d912c2d7897c209b0755eb4aa8546e2b1908f6cf44c9bc` |
| `r4` | `3cf8676f4abe2ec83bdf8364c48ed9a21900273505da17ab46732de523ff2094` | 127 / `bf9c2594278e57feeb06aff358a4ab0fe300e1e648b66a10f171ebfad131358a` |
| `r5` | `282f97162b2bfd682e9ec07fabef3f6e8a5638d75954384e46a3d6fb0e74cade` | 127 / `795e6942a17f99cb8ba7b497932f6926019dc3e362a0e61a5363616216f1ea27` |
| `r6` | `f04f64a0d051d6612d7b4b3642eb7846a29e4a103a4dd09a29d465b58f9cdad6` | 127 / `1e6dd3ec74fd5c930f7285eb85504d7ce06594a612e5ffdf25307f00d9bdd409` |

From `ca6232d` with the pinned tokenizer and library, use:

```sh
PYTHONPATH=TOKENIZER_LIB python -B -m analysis.educational_reviewer_results \
  finals --archive ARCHIVE --tokenizer TOKENIZER --panel educational-r4
PYTHONPATH=TOKENIZER_LIB python -B -m analysis.educational_reviewer_results \
  copies --archive ARCHIVE --tokenizer TOKENIZER --panel educational-r4 --out NEW_FILE
```

`copies` applies to completed profiles. For R3 use `finals` and preserve
both attempt records, the safety log, worker exit and the first decision
and receipt. To audit the settled prefix independently, reconstruct
`prepare` and `launch` at that commit, call `segment` with a fresh
`Budget(launch["pin"])`, the original jobs and prior completion IDs, and
inventory `order` sliced to its first label. The journal hashes and first
decision must match; the next reservation must equal `attempt` for the
original second request and there must be no response for it.

## Decision

R4 is the most promising next research reference: one semantic call,
current detailed output, educational policy, and full authenticated
evidence. The original packet is a useful regression comparator for
the correct folding repair; Phase A's evidence role remains a useful
diagnostic for unsupported specifics. Keep the 102-word profile as a
failed comparison. A next authorized study should target independently
asserted stress and load claims, preservation of sound ordinary methods,
and a genuinely missing record, each with a correct control and a
different realistic topic. Test safe first-draft repair and fresh review
of the exact revised lesson before requesting broader qualification.
Do not switch runtimes, change production, or enter either holdout.
