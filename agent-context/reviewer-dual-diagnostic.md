# Two-decision reviewer: comparison protocol

**Prediction before the run.** Giving each judgment the exact claim,
its authorized excerpts and the complete stated case should preserve the
decisive free-input objection on flawed 01, without rejecting the fixed
calculation on 08. The two-decision reviewer should use fewer model
calls and beat or match the existing scoped reviewer on the matched
development subset. No architecture advances on latency alone.

The primary comparison uses the unchanged v2 bundles for 01, 05, 08,
16 and 28, all accepted/flawed variants present. Compare `dual`, the
frozen `749316d` scoped run, and its same-input `v8` arm. Compare all
three profiles separately on the same four lift/catalogue development
controls. Do not read the reserved set. For each decisive claim inspect
support, challenge and final disposition; count correct objections lost,
unsupported objections promoted to rejection, and false support
corrected by challenge. Model calls, raw/unvalidated responses, tokens
and timed model-call seconds are separate from semantic grades.

The two model calls see the same packet and neither sees the other's
answer. The challenge owns admissibility, applicability and actual
conflict in one response. Python checks the outline graph, recomputes
declared calculations, restricts references to claim-authorized IDs,
and promotes a decisive challenge to a finding without another semantic
vote. Clear challenge plus unresolved support withholds. A conflict
between positive support and a decisive challenge is preserved in the
receipt; verify whether this rule corrects bias or creates false
rejections. The cited source set remains claim-local even when evidence
is shared physically across a batch. The bounded uncited index is only
for gap localization. Context and decomposition both differ from scoped;
the end-to-end comparison does not isolate those two effects.

## Configuration and capability interpretation

The prior four-arm score was A (off/JSON) 2/7, B (off/plain) 4/7,
C (on/JSON) 4/7, D (on/plain) 4/7. The reasoning-off plain-text point
estimate is better than reasoning-off JSON; it does not establish a
general advantage. The qualified-format candidate remains direct JSON
because its contract was met on every diagnostic JSON call, it lets
Python validate and act on the verdict directly, and the plain-text
extraction path used another call without correcting the underlying
judgments. This is an operational choice pending a larger paired
format comparison. Native reasoning did not improve on off/plain and
took about 4.5–5 times longer at the median.

To isolate a reference-model effect, replay the exact two-decision
messages, case order and schema from the saved inputs on a stronger
raw completion endpoint, matching temperature, reasoning setting and
budget to the extent the API permits. Score the same labels and retain
raw outputs, token counts and actual pricing if exposed. An agent
session with extra instructions is not a matched request. No direct
reference completion credential/endpoint has been found in the local
or workstation environment, so a reference result is not claimed.

Interpret the observed differences separately:

- Same local model, different context or call split: architectural effect
  in combination, not a higher-capability-model effect.
- Correct reason in a surviving semantic response but wrong terminal
  verdict: decision aggregation or contract, not necessarily model error.
- Matched raw-text versus direct structured request, judged before
  parsing: evidence about output constraints.
- Matched hosted/unquantized versus local quantized **same model**:
  evidence about weights or inference/runtime. A new model at a different
  provider cannot isolate this.
- Stronger model succeeds on the identical packet and contract while
  local fails: evidence of a gap in the tested model stacks. Claim an
  underlying-model limitation only if runtime/quantization alternatives
  have been ruled out.

The preferred candidate is the smallest one that satisfies the frozen
development checks without promoting plausible but ungrounded
objections. The complete v2 gate, independent repeats, and unopened
validation still precede production selection and story handoff.
