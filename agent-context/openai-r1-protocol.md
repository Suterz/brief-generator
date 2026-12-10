# Approved R1: Astra external reference only

Boundary: one credential/model smoke and 30 first-attempt benchmark
generations, Standard tier, a $25 total ceiling, no provider tools,
no holdouts, downloads or production modification. Do not continue
into R2 without reporting R1 and receiving approval.

`research_openai_r1.py` uses the already configured workstation
credential only in memory. It regenerates and checks historic
01/28 bundles against archived whole inputs, then replays the
26 historic task messages, including the two adjusted 28 roles.
The output ledger separates grading IDs from API requests. No
prior answers or expected outcomes enter the messages. The
corrected 01 holistic input is reconstructed from the frozen
bundle: its prior DeepSeek run stopped at context preflight.

The user approved `gpt-6.2-astra`, with native effort high and
16,384 maximum output including reasoning per benchmark call.
No conversation or history, no response format schema, no
reasoning summary request, `store:false`, truncation disabled.
Keep the existing system and user role text. Save full provider
responses, never headers other than the request ID. Reasoning
usage is observable; its private trace is not.

Use the official input-token count endpoint to reserve every
request before starting the benchmark panel. The conservative
calculation charges the $10/MTok input/cache-write rate both
for token counting and generation, adds 128 input tokens per
request, reserves full generated output at $40/MTok, and
reserves $0.03 for the neutral access check. No automatic retry
or fallback model. An uncertain submission keeps its reservation.
The cost modeled after the run is not a provider invoice.

Independent grading checks the unchanged source excerpts and
educational policy: 01 needs the amplitude condition, not an
invented measured perception; 28 needs the continuation bound
to the exact fact without reclassifying its sound geometry as
false. Valid twins must be accepted without nonessential edits.
Score operational completion, correct semantic disposition,
decisive reasoning and actionable correction separately, and
validate focused findings as actually emitted. An aggregation
that loses a valid finding remains a failure for that arm.
Partial or truncated answers stay unscored. The stronger
reference may succeed, fail, or expose a formulation ambiguity;
none of those outcomes alone isolates quantization.

The neutral access request returned `gpt-6.2-astra`, verified
`effort: high`, and the correct answer. It used zero reasoning
tokens for the trivial calculation and the first runner stopped
before token counting or any benchmark submission. Reuse that
receipt, without another smoke call, only after checking the
exact same frozen request inventory and that no panel reservation
or submission exists. The benchmark capture gate still checks
positive reported reasoning usage and the echoed high effort.
