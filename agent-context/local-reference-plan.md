# Local reviewer: matched replay and precision feasibility

## The first comparison

Replay the frozen Astra system and user messages byte for byte on the
installed DeepSeek IQ2_XS tandem stack. Begin with both variants of 01
and 28, which separate premise handling from citation routing. These are
known diagnostics, not new validation. Use effort 50 with native thinking
on, temperature 1.0, a 10,000-token reasoning cap, 11,800-token total
generation allowance and one measured 24,576-token slot. These settings
have produced complete calls in prior studies; DeepSeek effort 50 is not
equivalent to Astra `high`. The harness saves the rendered-input counts,
actual generation use, cap status, runtime identity and memory samples.

A cap blocks semantic scoring. If the trace spends most of the allowance
on redundant audits, test one fixed decomposition driven by the observed
failure, with full context in each call. A complete, incorrect verdict
instead warrants evidence-level diagnosis. On the same weights, the
installed `stock-tandem-base` build is a closer runtime comparison than
switching engines and model formats together. The stock and tandem
executables both advertise native reasoning budget and MoE cache controls.
Check load, rendered prompts, tokenizer counts and output budgets before
scoring either. Preserve the six-trained-expert routing throughout.

## What fits

The workstation check on 2026-12-10 showed approximately 1.1 TiB free on
the model filesystem, 61 GiB system RAM, 4 GiB swap and a 24,564 MiB RTX
4090. Prior 24K tandem runs on the installed quant used about 58.3 GiB
process RSS/PSS, peaked at about 13.5 GiB VRAM, and incurred major faults.
That is evidence of a paging-dependent working set.

- [ISTA-DASLab's model card](https://huggingface.co/ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF)
  documents the installed 155.23 GB backbone plus 110.60 GB shared
  IQ4_NL Engram. The smaller IQ2_XXS shares the same Engram and slightly
  outscored IQ2_XS on one of three published benchmarks. Those results are
  at effort 50, outside educational review; nominal bit width does not
  establish the direction of any reviewer change.
- [Unsloth's model card and linked mixing guide](https://huggingface.co/unsloth/DeepSeek-V4.1-Flash-1017-GGUF)
  document a same-base `UD-IQ3_XXS` (~394.8 GB with the publisher's
  161.3 GB Q6_K Engram; ~233.5 GB backbone) and larger Q4/Q8 alternatives.
  The guide permits alternate lookup formats but its example changes
  the Engram split index, so cross-publisher reuse is not established
  by linking the shipped shard. Reusing the verified IQ4_NL lookup
  would lower new data to ~233.5 GB and avoid changing lookup precision.
  Check tensor names, layouts, tokenizer, base revision and loader
  compatibility without modifying the installed verified table.
  The backbone alone would exceed combined RAM and VRAM by well over
  130 GB. The publisher's 3-bit resident sizing is 256–290 GB RAM plus
  VRAM. An SSD-backed trial would have to measure cold start, faults,
  and actual token throughput. For reference, nine earlier capped
  IQ2_XS whole-brief calls generated 11.4–12.8 tokens/second including
  prompt processing, with 8,000 reasoning tokens per call; no throughput
  figure is established for IQ3 on this host. Cross-publisher allocation
  and calibration would still differ, so interpret any result as a
  comparison of builds at different precision.
- [Qwen3.8-27B GGUF](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF)
  is a manageable alternative if the installed weights fail. UD-Q5_K_M
  (~19.87 GB on disk, ~18.5 GiB) leaves about 5.5 GiB of physical VRAM
  before KV/cache/runtime overhead; confirm the 24K slot under load.
  Q8 (~29.05 GB) needs partial offload even before overhead. The publisher
  recommends native thinking with temperature 1.0 and top-p 0.95.
  Its reviewer capability is unmeasured. Any download needs approval.

Use clean serial GPU ownership. No weights or hardware are changed by
this plan. Record speed as an observation after checking correctness.

## Precision compatibility check

Inspected installed headers and fewer than 5.8 MB of public GGUF
metadata using bounded byte ranges, against Unsloth revision
`dfcee0ec8d6b874c6663eca0fc55d90ab32534c8`. Main architecture and
expert metadata match (`deepseek41`, 384 routed, 6 active, 1 shared);
token vocabulary, merges, token types, special token IDs and tokenizer
preprocessing fields match by hash. The embedded chat templates
differ. Both Engram shards declare the single
`per_layer_token_embd.weight` tensor with shape `[256, 768022850]`.
The shipped quant types differ (`IQ4_NL` vs `Q6_K`) and split metadata
is six vs seven shards. A compatible controlled trial could use a
separate restamped copy of the installed Engram and the original
rendered input, but metadata agreement is not a load or inference
test. With restamping a full copy, allow about 110.6 GB extra working
disk space on top of the ~233.5 GB backbone. Keep the installed verified
shard unchanged. The additional DSpark metadata references an
[optional drafter](https://huggingface.co/unsloth/DeepSeek-V4.1-Flash-1017-GGUF/blob/dfcee0ec8d6b874c6663eca0fc55d90ab32534c8/dspark/README.md);
leave speculation disabled for a controlled precision comparison.

For a lower-resource alternate, Qwen3.8-27B publisher revision
`4af51b3542f775b0a8e4b310bfb3f17e01c306c9` lists
`UD-Q5_K_M` at **19,870,878,624 bytes** and `Q8_0` at
**29,047,086,048 bytes**, with independent LFS SHA-256 identifiers.
The choice between them is review quality versus offload overhead,
to be measured at identical prompts and fixed context/reasoning
settings if a download is authorized.

## Authorized high-precision experiment

The pinned Unsloth Q4 and Q8 packages list 500.71 and 508.38 GB,
respectively. Both use the same 202.76 GB MXFP8 lookup in shard 8 of 9
(the LFS SHA-256 is identical). Bounded header reads identified
native MXFP4 routed tensors in both sampled expert shards and
BF16 in the Q8 dense shard (Q8_0 in the corresponding Q4 shard),
with six routed experts active. `Q8_K_XL` is the build name; it
does not mean its routed experts are stored at eight bits.
The installed tandem build identifies MXFP4, BF16, Q8_0 and IQ4_NL
but did not recognize the publisher's type-43 lookup in the
library probe. The selected first download is therefore the
**305.62 GB Q8 backbone**, retaining the local IQ4_NL lookup in
a separately stamped copy. The Q8 backbone is only ~7.67 GB
larger than Q4. Hold the prompt/template, lookup and trained
routing fixed where the loader permits, and verify before scoring.
No live support or inference quality is claimed from metadata.

The Unsloth Qwen3.8 Q8 download matched the published length
but failed the LFS SHA-256 (`5b51e2b0…` observed versus
`a680f44a…` expected). Three byte-range spot checks matched the
repository response; this does not establish the rest of the file,
so it was quarantined without inference. The independently pinned
`ggml-org/Qwen3.8-27B-GGUF` Q8 at revision
`04022f64f79dd60cc01a1916a0021683f6bf5a06` (**28.60 GB**)
verified against its published SHA-256 (`33adc123…`).
The installed `b11870` loader failed before inference on a
missing `blk.0.ssm_beta.weight` tensor. The retry uses a separate
verified `b13146` CUDA 12.8 release, keeping the verified model
artifact and matched study messages unchanged. Both startup paths
have independent receipts.

## Immediate Q8 gate: 12 exact holistic cases

Run the four historical 01/28 cases first, followed by the eight
frozen compact self-evaluation transfer cases, on the original
single-call holistic instruction. Preflight must reproduce the IQ2
rendered prompt hashes, native effort and reservations. The Q8
serving allocation and longer client deadline are recorded separately;
they do not change prompts or model token limits. Score each case
independently for completion, disposition and necessary correction
quality. Include measured GPU and process memory, token usage,
and first-pass/changed-setting results separately. Any goal of 12/12
requires 12 independently correct verified outcomes, not merely
responses with verdict headings. Hold for a report before broader
qualification even on success. The IQ2 replay of the older 40 compact
briefs is deferred; both holdouts stay sealed.

At the Dec 11 storage snapshot, the shared model filesystem had
819,459,911,680 bytes available, with 13,023,532,096 bytes of the
Q8 backbone still outstanding. Eight backbone shards total
305,618,730,605 bytes; the separate verified lookup copy adds
110,595,290,816 bytes (416,214,021,421 bytes total). Projected
available space after both finish: 695,841,088,768 bytes before
small receipts and variations in other disk use. Partial shards
are included in present disk use and are atomically published
without a second full-sized copy. The temporary Engram file becomes
the final file via a link, so it is not an extra 110.6 GB on top
of that calculation. The existing quarantined 29.05 GB Qwen
download is already included in the free-space snapshot. No existing
verified weights may be removed.
