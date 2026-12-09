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
