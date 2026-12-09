# Focused reviewer and capacity screen

**Prediction before the run:** at least one bounded verification task
will finish naturally on cases that saturated DeepSeek's unrestricted
whole-brief trace. Finishing is insufficient: the combined result must
identify the original flaw without rejecting the valid twin. In
particular, correct geometry without an authorized source is not proof
that a citation is adequate.

The first arm runs facts/observations, explanations/applications, and
evidence attribution on the same six whole briefs (01, 05, 28).
`research_focused_review.py` verifies the saved packet and prior
model-facing evidence bytes from `holistic-deepseek-ab531a4` before
changing the task instruction. No known target is in any new prompt.
Three fresh native DeepSeek sessions, one per task set, run serially.
The 18,432 window avoids the old 16,384 reserve shortfall on corrected
01; the 8,000 reasoning and 9,800 completion budgets are unchanged.
Because task scope, common scope instructions, and context differ from
the old holistic run, don't attribute a performance difference to
decomposition alone. Within this run the three tasks share the same
complete packet and budgets.

Verify effective slot capacity using the server properties. Report
rendered prompt, actual prompt, planned context reserve, reasoning
and completion fractions separately. A reasoning cap hit remains an
operational nonverdict even with a normal final stop. A brief counts
as captured only when all required calls finish. Call time plus model
loading and verification costs matter; a faster individual task is
not a lower cost per correct complete brief. GPU and host memory
samples include swap and major-fault counter data.

If a specific task saturates on compound judgments, split only that
responsibility and reuse unchanged receipts for the development
comparison. If the trace finishes naturally but the answer is clipped,
raise the completion allowance. If full input and planned output do
not fit, change context only. Use one matched replay to test the
identified cause, before choosing a fixed task configuration. Treat
repeated utilization past 85% as a signal, not automatic permission
to raise every limit. A complete but factually wrong response is
evidence against budget exhaustion being the sole cause.

Window rungs of 24,576, 32,768 and 65,536 are available for research
experiments, not validated hardware settings. Before selecting a rung,
measure the longest in-scope historical/development packet and one
ordinary replay. Require verified slot size, sufficient output room
and stable inference. On a decision-relevant rung also collect the
server process's RSS/PSS and disk or paging activity; host-wide
samples alone do not establish what that process consumed.

No new benchmark split, production reviewer, model download, paid
inference, or media is part of this screen. Both holdouts remain
closed until their existing gates. No production reintegration
without the agreed report and approval checkpoint.
