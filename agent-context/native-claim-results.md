# DeepSeek native claim probe: first capture report

`capability-2c03501` used the complete authorized claim packets, native
reasoning and unconstrained answers. The local IQ2_XS/Engram stack
produced 17 normal final stops, but three hidden reasoning traces hit
exactly 5,500 tokens. Under the frozen preflight rules, only 14 captures
are scorable: **8/10 primary and 6/7 repeat**. All complete primary and
repeat requests had matching prompt usage, no prompt reuse, a separated
reasoning trace and a nonempty final answer.

| Pass | Calls | Prompt | Completion | Reasoning | Call time | Median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primary | 10 | 9,742 | 35,814 | 32,122 | 2,801.31 s | 272.08 s |
| Repeat | 7 | 6,455 | 22,775 | 20,186 | 1,805.75 s | 220.25 s |

## Evidence-based judgment

| Topic | Defective variant | Valid counterpart |
| --- | --- | --- |
| 01 | Both complete answers identified missing harmonic amplitudes and conditioned the comparison on appreciable upper harmonics. The repeat hedged its headline but proposed the necessary qualification. | Both recognized the stated amplitude assumption; added perceptual precision was nonmaterial. |
| 02 | Both recognized `y` and distinguished stiffness from unconditional load capacity. The primary proposed a usable qualification. The repeat's suggested wording says a larger `I` lowers stress “for comparable section modulus”; with equal section modulus and moment the maximum stress is equal. Do not credit that patch as written. | The answer recognized the core explanation, but the trace reached the cap; not a scored accept. |
| 05 | Both traces reached the cap. Both final answers found the singular test animal and proposed fixing the attribution, but that evidence is descriptive, not scored. | The complete answer accepted the result and verified the exact fraction. It nevertheless requested a redundant notation change. |
| 16 | Both complete answers noted that the evidence does not establish “first”. Both also inserted “usually” or “typically printed first”; the primary's sole proposed replacement retained unsupported order. The repeat separately offered a version that does remove the claim. | The complete answer asked for a qualification because the source notes that two well-separated colors can sometimes share one block. This is a real source detail, not a fabricated objection, but it is an overcorrection on the frozen educational key, which accepts the general mechanism. |
| 28 | Both complete answers missed the citation defect and requested a terminology change. The authorized passage ends mid-sentence before the true-size and foreshortening clauses. The model supplied plausible geometry from its own knowledge and treated it as excerpt support even without the uncited continuation in its packet. | Both complete answers accepted the same geometry when the continuation actually was authorized. |

On the primary scorable responses, decisive material defects were
recognized in **3/3** (01, 02, 16), with **2/3** giving a consistently
source-grounded correction. The sole scorable citation-gap case
missed (**0/1**). Frozen valid disposition agreement was **3/4**,
including one optional/unnecessary minor edit. This is not a combined
accuracy metric; it separates what the model noticed, what it chose to
correct, and whether the correction actually resolves the defect.
The repeat reproduces the 28 miss and the 16 order-qualification issue.
Do not pool these scores with the earlier four-arm diagnostic
(2/7, 4/7, 4/7, 4/7), whose packets and reasoning budget differed.

The user-facing issue is narrower than “the model cannot reason.”
Native free form recovered distinctions that fragmented reviewers
missed on 01 and 02. Evidence attribution still failed when the
model knew a correct fact but needed to determine whether the actual
supplied passage said it. It also did not reliably preserve its own
findings in the proposed correction. Formatting alone cannot explain
those complete captures.

The conditional whole-brief worker correctly withheld its launch
because the capture inventory was incomplete. Replay only the three
budget-saturated requests at 8,000 reasoning tokens, the same 12,288
context, original seed and exact messages, with up to 10,000 total
completion tokens. Keep the original outputs and note the budget
change in all comparisons. No other claim and no held-out case is
rerun for this intervention.

## Capped-only replay and combined diagnostic

`capability-capped-b4d053f` produced all three previously missing
complete captures with the original prompts and seeds. Reasoning use:
6,063 and 6,931 tokens in the primary, 6,171 in the repeat; none reached
the 8,000-token cap. The calls took 1,640.45 seconds. Counting the first
run, the investigation made 20 calls and used 6,247.51 call seconds;
17 responses now qualify as the complete 10+7 capture set. Keep the
three capped responses in the cost and failure receipts.

- Corrected 02 explained `EI` and why the changed `y` or section modulus
  matters. It judged the original positive valid at its teaching scope;
  the extra terminology suggestions were not material.
- Both complete flawed 05 answers identified the single test animal
  and supplied a sufficient replacement. They also distinguished what
  the authorized excerpt establishes from the experimental description;
  that was not an independent basis to count an additional material
  error in the frozen benchmark.

Combined primary outcomes, keeping the 8,000-token replacements marked:
**4/4 material defects recognized**, **3/4 material patches clear the
defect without leaving an unsupported qualification**, **0/1 citation
defects recognized**, **4/5 valid dispositions** on the frozen key.
Both repeats still missed the crucial source-boundary test when it
was presented (28 flawed fails on primary and repeat). The 16 flawed
repeat additionally offers a viable alternative while also retaining a
contradictory “typically first” suggestion. No model configuration was
selected from this isolated probe.

The next ablation is one free-form whole-brief call, with 16,384 context
and an 8,000-token native trace budget to avoid the observed operational
limit. Because the base probe contexts and budgets differ, report any
improvement as a system comparison, not a pure context-only effect.
