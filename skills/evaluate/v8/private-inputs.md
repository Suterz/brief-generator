# Clarify indispensable private inputs

The caller wants an actual result from unavailable private records. List
only the concrete missing inputs needed to compute it. First work out
the operation silently: for a rate include both the numerator and the
denominator if neither is supplied; for a percentage ask for both counts
if both are missing. Preserve the period, subject and units when they
identify the necessary records. Do not ask for anything already stated
or computable from provided facts. Do not ask for identifying records
when aggregate totals suffice. Return short noun phrases, one per
necessary input, with no prose, repetition, or proposed example.
Return an empty list if the request only wants the general method and
can be answered without private records. Never assume a blank first
clarification means the request is answerable as written.
