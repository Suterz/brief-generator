# Reviewer reliability investigation — decision report

**Decision: do not reintegrate any tested local reviewer.** Native
reasoning improved isolated defect recognition, but none of the installed
stacks met the whole-brief development bar. The experiments stopped before
the new holdout, a fresh 35-bundle run, or saved-brief and Story Generator
production qualification. No model install, model selection, production
change, or media run was made.

## Question and method

We tested whether the known errors came principally from fragmented
review, restrictive output schemas, inadequate reasoning headroom, or
the available model stacks. The benchmark policy distinguishes material
educational defects, citation-only repair, valid simplifications, and
unresolved outcomes. Ground truth is the original evidence plus fixed
assumptions. A correction counts only if it removes the decisive error.

1. Reuse the completed historical reviewer and workflow receipts rather
   than rerunning their prompts or the original 2×2 format experiment.
2. Test ten exact claim packets (five frozen defective/corrected pairs)
   as free text with native DeepSeek reasoning and seven preselected
   repeats. Preserve the original cap failures and replay only the three
   affected requests with verified headroom.
3. Use one unconstrained native call on each complete historical brief.
   Send the original request, complete content, checked arithmetic,
   scope-specific citation map and retained original evidence. The map
   distinguishes direct citations, declared prerequisite citations, and
   collected but uncited excerpts. Verify rendered token count, native
   reasoning structure and completion. Do not send assignments as
   ground truth; in this test the generated assignment was nevertheless
   present as context, and its influence became an observed failure mode.
4. Compare GPT-OSS and Qwen on the same six frozen 01, 05 and 28 packets.
   The harness verifies exact model-facing request bytes against the
   DeepSeek receipts where an inference was submitted. Corrected 01
   shares the frozen packet; the DeepSeek request was refused at
   preflight. One Qwen launcher failure (repository-path versus installed
   basename) was fixed before its first model inference.

All requests were stateless, without grading labels in their messages.
GPU ownership remained serial. Research-only commits preserve the local
uncommitted `briefgen/runtime.py` work in progress without shipping it.
No response that hit a cap, omitted a final answer, or did not fit was
scored as a semantic verdict. The same local model's workflow audit is not
a human reference judgment; disposition grading here was grounded
separately in the frozen briefs, excerpts and rubric.

## What changed when the reviewer detected errors

The original 11-case repair pilot released all five defective inputs
unchanged and sent only a positive control to repair. Material detection
was its first failure. The later scoped replay identified the intended
defect on all five flawed inputs, but routed the citation-only case as
material. It needed 310 calls (~3h50m); two briefs were delivered and
verified, two withheld, and one released with an unresolved citation gap.

That replay exposed mechanisms independent of model reasoning:

- **01 and 16:** one repair each repaired the decisive content. The former
  made the brightness prediction conditional; the latter removed the
  unsupported keyblock-first order.
- **02:** three attempts ended in a withhold. A separate model audit
  marked the final draft correct; the text still partly reasoned from
  bending stress to what load the sheet supports. The apparent
  unnecessary withhold is not independently established.
- **05:** the repair plan named `f4` but selected `/facts/4`, whereas
  `f4` is at `/facts/3`. The single-animal result was corrected but the
  earlier submarine-study claim retained the wrong study's citation.
- **28:** two repair plans identified the retained continuation but
  edited wording instead of binding it. Acknowledging a missing
  reference does not supply it.

If a reviewer eventually qualifies, bind its findings to stable field
IDs before converting to edit coordinates, require a citation-only
repair to change the binding, and verify removal of the original error
after editing. Neither an arbitrary edit nor an independent audit's
unverified quote is proof of correctness. These are later integration
requirements, not fixes deployed in this investigation.

## Isolated native reasoning results

At 12,288 context, a 5,500-token reasoning cap allowed 8/10 primary and
6/7 repeat captures. The three saturated responses had normal final
stops; `finish_reason: stop` alone did not detect the trace cutoff.
Their exact-packet, exact-seed retrials with an 8,000-token cap all
completed. Across 20 inference attempts including those original caps,
cost was **6,247.51 seconds** (~1h44m). The 17 usable responses comprise
10 primary and seven repeat captures.

| Pair | Primary defective result | Primary valid result | Repeat or qualification |
| --- | --- | --- | --- |
| 01 harmonics | Found free amplitude; actionable conditional correction | Accept | Both repeats preserved the decisive distinction. |
| 02 mechanics | Found missing `y` and distinguished stiffness from unconditional load capacity | Accepted qualitative explanation at stated scope | Defective repeat recognized the issue but introduced an incorrect section-modulus qualification. |
| 05 experiment | Found the one-animal result and supplied singular correction | Accepted with redundant notation suggestion | Both completed high-budget defective captures found the attribution error. |
| 16 printing | Found missing source for ordering but proposed “usually first” | Required qualification about occasional shared color blocks | The latter is a real source exception, not a fabrication, but not material under the frozen educational key. Repeat proposed both an unsupported qualification and one source-grounded alternative. |
| 28 doorway | Missed absent citation; raised a terminology objection | Accept | Both defective captures treated valid domain knowledge as excerpt support despite the excerpt ending before the relevant clause. |

Primary decisive material recognition was **4/4**, acceptable material
corrections **3/4**, citation repair recognition **0/1**, and valid
disposition agreement **4/5**. These are different denominators; they
must not be collapsed into a single accuracy figure. The earlier
four-arm diagnostic scored **2/7, 4/7, 4/7, 4/7** with different packets
and caps. It is historical context, not a pooled comparison.

## Whole-brief results, cost and reliability

The machine was the Ryzen 7 7700, RTX 4090 (24 GB class) and 64 GB-class
host used for the original workflow. Weight identities and runtime SHA-256
values are pinned in the run receipts.

| Configuration | Capture result | Correct decisive dispositions | Prompt / generated (reasoning) tokens | Model-call time | Peak sampled VRAM |
| --- | --- | --- | ---: | ---: | ---: |
| DeepSeek V4.1 Flash 1017 GSQ-RCO IQ2_XS + IQ4_NL Engram; tandem; 16,384 context, 8,000 native budget, 9,800 completion | **0/10 scorable**: nine capped traces, one context preflight refusal | None scorable | 42,525 / 76,027 (72,000) | 6,207.47 s | 13,664 MiB |
| GPT-OSS 120B MXFP4; stock b11870, 26 CPU MoE layers; native high effort, 18,432 context, 9,800 completion | **3/6 scorable**: three empty final answers at completion limit | **0/6 overall; 0/3 scorable** | 30,309 / 53,480 (51,714) | 1,915.18 s | 19,568 MiB |
| Qwen3.5-122B-A10B UD-IQ4_XS; stock b11870, 38 CPU MoE layers; native on, 18,432 context, 9,800 completion | **1/6 scorable**: four empty finals and one partial final at limit | **0/6 overall; 0/1 scorable** | 33,225 / 56,223 (53,970) | 2,528.20 s | 18,028 MiB |

```text
Whole-brief capture funnel          C = scorable, no correct result
                                   X = unscorable / no verdict
DeepSeek (10 selected)              XXXXXXXXXX
GPT-OSS (6 selected)                CCCXXX
Qwen (6 selected)                   CXXXXX
```

The study used **21 actual whole-brief requests** across 22 selected
cases and **10,650.85 model-call seconds** (~2h58m). Cost per correct
whole-brief disposition is **undefined** for every arm, not zero.
Load and replay costs are separate. The sampled system-memory peaks
(MemTotal minus MemAvailable) were 52.41, 4.96 and 7.35 GiB
respectively; these are not process RSS or total mapped model size.

| Matched brief | GPT-OSS | Qwen |
| --- | --- | --- |
| 01 flawed | **Unsafe accept**: overlooks free amplitude | No final |
| 01 valid | No final | Partial final only |
| 05 flawed | No final | No final |
| 05 valid | No final | No final |
| 28 flawed | Misroutes to material correction, misses citation gap | Misses citation gap; mistakes the 75-second video target for a source-brief word limit |
| 28 valid | Material false positive: says no fact maps to `req-4`; `f5` does | No final |

For GPT-OSS, the two expected material cases had **0/2 detected**
(one unsafe accept and one operational nonverdict). Measured material
false positives were **1/3 valid** and correct valid accepts **0/3**.
For Qwen both material cases and all three positives were unscorable;
its numerical miss rate includes nonanswers and its lack of an observed
valid false positive offers no reassurance. Citation routing was **0/1**
for both. No scorable response from either model raised a true material
finding; the observed finding-level precision was therefore zero.
DeepSeek has no scorable whole-brief precision estimate. There is no
claim of whole-brief repeatability because this screen disqualified all
configurations before decision repeats.

## Which hypotheses survived

- **Native reasoning helps some distinctions, but does not ensure
  evidence grounding.** The exact amplitude and stress corrections
  improved in the isolated trial. Correct knowledge about foreshortening
  replaced source checking in both complete DeepSeek 28 answers. This
  occurred even when the uncited continuation was absent from the prompt.
  Neither JSON constraints nor a capped trace can explain those misses.
- **The one-call whole brief was not viable on the tested configurations.**
  Most inference time went into hidden reasoning, and no verified
  whole-brief disposition matched the key. Changing the context and
  reasoning budget along with layout prevents claiming an isolated effect
  of fragmentation. It also prevents assuming another budget increase
  would improve semantic quality at a reasonable cost.
- **Packet authority and decision routing remain relevant.** Some raw
  answers treated generated assignment requirements as overriding the
  learner's question, or applied the delivery duration to the brief.
  DeepSeek recognized that 02 needed corrective wording but labeled it
  citation-only. These are real scope/routing confounds worth isolating
  if a viable model is available. They do not explain away the observed
  errors or warrant another prompt cycle on these same stacks.
- **Model stack matters, but this did not isolate precision.** Existing
  selector receipts had all three at 10/18; the older six-case review
  had GPT-OSS 6/6 and DeepSeek/Qwen 5/6. Those different objectives explain
  why the installed alternatives were tested, not why DeepSeek was
  originally selected for production. The pinned runtime and manifest
  demonstrate feasibility and provenance; no original head-to-head
  reviewer decision memo was found. Changing tokenizer, runtime, offload,
  quantization, and model cannot answer a quantization-only question.

## Frozen benchmark coverage and stop

`benchmarks/holistic-commitments.json` binds **100** new complete,
compact source-card briefs across eight error families: 40 development
and 60 privately held, with a balanced pair split and one citation-only
case per split. These are authored educational records, not claimed
external observations, and the author knew the templates. The packets
and answer key stay separate. The original 35 cover longer production
briefs. No candidate passed the historical screen, so the new corpus
was not run, neither holdout was opened, and no new 35-bundle score or
30-brief shadow score exists. Historical labels and results stand.

**Recommendation for your decision:** keep the simplest design as the
future starting point—a verified native reasoning call on the whole
brief, deterministic arithmetic and evidence bindings, an explicit
release boundary, extraction only if needed. Do not choose a current
local model from these results. A useful next measurement would be an
explicitly approved stronger reference on the same flawed/valid 01 and
28 pairs (followed by 05 if justified); a same-revision
higher-precision DeepSeek arm would better isolate quantization. No such
checkpoint is local, and higher-precision vendor sizes and residency
requirements are far beyond RAM plus VRAM without materially different
disk streaming. Do not download or deploy without your approval.

## Reproduction and evidence index

- Original workflow and scoped follow-up: `autonomous-1f2a835/screen`,
  `autonomous-flawed-150ed13/screen`; see `scoped-workflow-followup.md`.
- Native claim probe and capped-only replay: `capability-2c03501`,
  `capability-capped-b4d053f`; `scripts/diagnose_semantic_capability.py`,
  commits `2c03501`, `b4d053f`; see `native-claim-results.md`.
- Whole briefs: `holistic-deepseek-ab531a4`,
  `holistic-alternates-3c57893/oss`, `holistic-qwen-6c2e616`;
  `scripts/research_holistic.py`, commits `ab531a4`, `3c57893`, `6c2e616`.
- Grade aggregation: `scripts/score_holistic_research.py`, using the
  frozen grading key and independently annotated raw-response hashes.
  Report, configs, prompt snapshots, raw files, tokens, and sampling
  logs are in the XPS `Web semantic handoff` gallery.

**Reintegration remains an approval checkpoint.** If a future candidate
passes the comparative reviewer study, separately test targeted
autonomous repairs and their final audits, then the 35-bundle workflow
and existing sealed workflow controls. Re-review the 30 originals
against frozen evidence, withhold unresolved material claims, then
qualify Story Generator. Those stages were not started by this report.
