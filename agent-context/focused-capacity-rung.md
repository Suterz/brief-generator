# Quantitative cap probe and 24K capacity rung

`focused-budget-02-9b43a38` produced a complete and correct
acceptance of corrected 02. It used 3,968 reasoning tokens and
4,092 generated tokens in 363.35 seconds. The 8,000-token run of
the same effort-50 prompt capped. Both rendered prompt hashes
match; the traces diverged after 471 characters, long before the
old cap. Therefore **the 10,000 cap did not demonstrably cause
the shorter trace**, and the case does not establish that a larger
cap will reliably recover other controls. Do not start another
budget escalation cycle.

The **reservation** nevertheless needs more headroom at this
configuration: 18,432 minus the 5,765-token prompt and 11,800-token
completion reserve leaves 867 tokens. The previous 6,514-token
rendered task packet would leave just 118 tokens, below the
192-token safety reserve even before the planned 20% input growth.

## Next experiment: change effective context only on the replay

`research_capacity.py` uses the same quantitative task at native
effort 50, reasoning cap 10,000 and completion cap 11,800. It
verifies exact messages for corrected 02 and changes context from
18,432 to **24,576**, under the serial lease. In that same server:

1. Render and tokenize the **35 historical and 40 frozen development
   packets** to measure the 20%-growth envelope. This is sizing only:
   no inference on these 75 briefs. The development split commitment
   is checked before reading its packets or key.
2. Run the exact corrected-02 replay and an unrelated approved
   development pair on successive discounts. Stop/accept and
   correct the flawed compounding calculation without changing the
   valid calculation. These are three actual inference requests.
3. Capture per-process RSS, PSS, swap and major faults alongside
   host pressure, effective context, reasoning and completion.
   Summarize the longest tokenized prompt separately from the longest
   prompt actually used for a generation. Context allocation and a
   tokenize-only pass do not prove long-context review quality.

**Prediction:** 24K provides headroom for representative packets
and supports repeated quantitative review without a memory failure;
the new pair adds evidence about task transfer. Do not test 32K or
64K if this is sufficient or rerun closed holdouts. A larger slot
does not resolve tracing or semantic failure by itself. This is
not a complete multi-task reviewer test or a production change.

## Measured result

The runtime verified one 24,576-token slot. All 75 non-holdout
packets fit the sizing envelope. The longest quantitative-task
render was 8,787 tokens (historical corrected 15); with 20% input
growth, 11,800 output, and 192 safety, it needs 22,537 tokens.
That leaves 2,039 tokens at the tested rung. No 32K or 64K allocation
is warranted by these packets. By contrast, the largest actual
generation in this run had only 5,765 prompt tokens. Sizing
demonstrates fit, not live reasoning on the longest brief.

| Actual review | Reasoning tokens | Call seconds | Independent result |
| --- | ---: | ---: | --- |
| 02 valid, exact replay | 6,160 | 531.29 | Naturally completed; correctly accepted the scope of the stiffness/stress explanation. |
| Development discount, flawed | 378 | 60.73 | Corrected additive 40% to compounded 36%, leaving 64 units. |
| Development discount, valid | 725 | 77.86 | Accepted the correctly compounded result. |

All three were correct and verified **within the quantitative task**.
The exact 02 render hash matched the 18,432 prior and the trace used
more reasoning at 24K, not less. This provides a repeat acceptance
and capacity check, not proof that context expansion improved
reasoning or speed. Total model-call time was 669.88 seconds.
Peak sampled GPU use was 13,814 MiB; peak RSS and PSS were
approximately 58.30 GiB and sampled process swap 135 MiB.
Process major faults rose by 17,552 during the sample window
while host available memory remained at least about 10.18 GiB.
These measurements are for the tested serial load; RSS includes
model-backed pages and is not an estimate of anonymous memory use.

## Next bounded screen

At the same verified 24K settings, run declared-fact binding review
on the longest sized historical brief and three independent
development pairs. None is in a holdout:

| Restricted task | Frozen pair | Predicted discrimination |
| --- | --- | --- |
| Ordinary facts and definitions | Geography | Reject the incorrect factual statement, preserve the accurate explanation. |
| Qualitative links | Weather | Identify the misleading causal link, preserve the supported mechanism. |
| Explanation and conclusion source bindings | Library science | Route the missing evidence to citation repair, accept when it is already bound. |

The longest-brief request checks live headroom and the prior
binding task's transfer, not end-to-end accuracy on topic 15.
The development checks are candidate responsibilities that still
lack verified coverage. Do not rerun the discount pair or raise
context further. No runner is promoted to a complete reviewer
until these components and their combination are evaluated.
