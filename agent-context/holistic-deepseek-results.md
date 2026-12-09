# DeepSeek whole-brief screen: operational failure and model crossover

`holistic-deepseek-ab531a4` produced **0/10 scorable captures**, not an
observed semantic score of 0/10. Nine requests generated final answers
with a normal `stop`, but all nine reached the 8,000-token hidden
reasoning cap. Corrected 01 did not run: its 6,404-token prompt plus
9,800-token completion reserve and 192-token headroom total 16,396,
12 tokens above the 16,384 context. No prompt was silently cut.

The nine calls used 42,525 prompt tokens and 76,027 completion
tokens, including 72,000 reasoning tokens. Total model-call time was
6,207.47 seconds (~103.5 minutes), median 687.43 seconds. Peak sampled
GPU use was 13,664 MiB; peak system memory in use was about 52.4 GiB
and sampled swap use about 1.29 GiB. These are host-wide measurements,
not exclusive process allocations. The research screen is not
economical or reliable on this tested configuration. Do not raise
DeepSeek's whole-brief budget again on the same panel.

The capped finals remain diagnostic only. They can reveal failure
modes, but must not enter the scored denominator as normal decisions:

| Artifact | Descriptive finding |
| --- | --- |
| Flawed 16 | Identified the unsupported order and proposed removing it, avoiding the isolated answer's insertion of “usually first.” |
| Corrected 16 | Noted that the sources cannot establish order, then withheld because the intermediate assignment asks for it. This is a conflict between the synthesized assignment and what the original educational objective can support; more knowledge alone does not resolve the priority. |
| Flawed 02 | Identified the missing `y` and distinguished stress from stiffness, but routed the required wording correction as citation-only. |
| Flawed 05 | Distinguished the one-animal result in the later study from the plural attribution in the earlier study, and requested a material correction. |
| Flawed 28 | Missed the actual citation binding and instead objected to incidental phrasing. |
| Corrected 05 | Called the pre-existing checked arithmetic reference a citation defect while recommending the same evidence-map placement already shown. |

These are additional hypotheses to compare, not new production rules:
assignment scope can be mistaken for independent truth; findings about
which text is inaccurate can be lost at the decision boundary; and the
reviewer can invent a bookkeeping defect despite correct deterministic
metadata. Removing JSON constraints did not remove those risks.

## Next discriminating arm

Run installed GPT-OSS and Qwen **serially** on 01, 05 and 28 pairs,
under model-appropriate enabled reasoning. Preserve the exact
whole-brief messages already submitted to DeepSeek. The runner checks
their byte content against the available request receipts; corrected
01 has a frozen packet but no executed DeepSeek request. Both alternates
use 18,432 context and the same 9,800-token completion limit; the
context and native runtime differ from DeepSeek and are separately
recorded. Separate operational viability from semantic performance.
Do not consume either holdout unless development and frozen full-brief
checks eventually justify it.

No higher-precision DeepSeek variant is installed. The [Unsloth
deployment guide](https://unsloth.ai/docs/models/deepseek-v4.1-flash)
lists a higher-precision `UD-IQ3_XXS` at about 394.7 GB on disk,
of which about 233.5 GB is non-Engram weight data, before runtime
overhead. It lists `UD-Q4_K_XL` at 500.7 GB total and about 298 GB
non-Engram. The present 64 GB-class host plus 24 GB VRAM cannot hold
those working sets resident. This does not rule out another compatible
SSD-streaming runtime; it means such a test would add paging, more
disk traffic and a changed serving stack unless compatibility is
demonstrated. These are vendor sizing figures, not a local benchmark
or proof of better reviewer judgments. No weights were downloaded.
