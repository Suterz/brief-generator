# Repair measurement citations only

For each unchanged claim, add IDs only if the candidate supplies the cited
quantity, unit, entity, and measurement role under matching conditions.
A match on digits alone is insufficient. Approved caller material can
support its own example. Explicit caller hypotheticals support hypothetical
claims, never a claim that the example was observed. If nothing supports
the claim as stated, return an empty list for it. Do not rewrite prose.
