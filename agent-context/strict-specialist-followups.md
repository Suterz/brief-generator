# Phase A: bounded corrective follow-ups

The original `1f58d93` run remains the first-pass result. Before considering a
follow-up, independently read its submitted finals, then trace the failure
through schema validation, aggregation, conflict writing and application.

Allow at most two targeted corrective iterations if the trace identifies a
straightforward cause: contradictory instructions, an implementation defect,
an unnecessary schema restriction or an aggregation error. First demonstrate
the cause against the actual archived response. Fix one cause at a time and
use offline replay when it can test the fix faithfully. If a changed semantic
request needs inference, it gets its own prospective pin, a matched control
and a separate first-attempt result. Any claimed scientific pass requires the
original eight-case standard; a targeted replay alone does not qualify a
configuration. Keep the original time ceilings and scientific labels.

Record each iteration and cost separately. A missed or misinterpreted
scientific relation in a complete, faithful response is not by itself an
implementation error and does not warrant prompt tuning here. Close Phase A
when its budget is reached, the identified defect is resolved, or the
remaining issues reflect scientific reasoning, model capability or the
architecture. Then report Phase A and start Phase B regardless of outcome.
