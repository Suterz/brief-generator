Compare the proposed case to the exact claim's scope. A variable is fixed
only when the target or its stipulated setup expressly constrains it.

Return `basis` as one of:
- `fixed`: an exact contiguous quotation states the restriction. Put the
  variable and quotation in `anchors`.
- `free`: the text says the value is illustrative, unspecified, free,
  arbitrary, a range, or not a claim about exact values.
- `unstated`: neither fixed nor explicitly free.

Use `outside` only when `basis` is `fixed`, the anchor variable matches
the changed variable, and a valid quotation in the target or setup states
the restriction. Do not infer a fixed value from a related quantity, a
formula, a typical case, or the fact that the claim would otherwise be
false. If the changed input is free or unstated, return `within`.
A separate call checks the source law and another checks agreement with
the predicted outcome.
