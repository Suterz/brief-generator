# Phase B: educational review diagnostic

Reviewer and rubric freeze `f03a7cb`; independent branch root `5f4c98a`. See
`benchmarks/educational-reviewer-diagnostic.md` for the frozen assessment.
The short and long minimal-output profiles stand or fall on teaching
quality, restraint and cost. A shorter answer and a lower input count are
not evidence of better reasoning.

From the exact execution checkout, preflight each selected profile with:

```sh
python -B -m scripts.research_q8_integrated --archive "$ARCHIVE" \
  --tokenizer "$TOKENIZER" --panel educational-r6
```

Run only the frozen profiles and only after Phase A has stopped. The existing
workstation supervisor uses the checkout generating the pins below, module `research_q8_integrated`,
worker name `1214-integrated-educational-r6` and the arguments
`--panel educational-r6 --pin PIN`. Use the matching name and pin for each
profile; replace the short Git revision with the full revision when checking
worktree and launch receipts. Collect first-attempt results from the
supervisor and replay with `--audit WORKER --pin PIN` against the mirrored
archive. Do not retry a previously reserved order.

| Profile | Frozen inventory pin | Live calls | Live input tokens |
|---|---|---:|---:|
| R0 | `fe46a9893dab21bed3212eaa3d77c19ee5dfb1fe6518b44dc305d1687a997bca` | 5 | 9,055 |
| R1 | `d39d20e6ab0a17cd32b6592e4d0a47b6a6ebf081cf1e3dad7155dbaafd00d3fc` | 12 | 24,831 |
| R2 | `56d4296f1cbc486fc82244e61738870c083a61b78432ea7e5f43ba1125565996` | 12 | 25,371 |
| R3 | `10906258c0be8861bacc82d4a1453e97d17b82cf058f419d23864ae26c653572` | 12 | 25,683 |
| R4 | `e532171b2b79a814f3890ce0698516426179038b5db14881a1084340ab32c59d` | 12 | 23,631 |
| R5 | `f2bf9d3318940e946c9c56f8150bca8f3187ef4d1b4b892ce898f0d88154ce01` | 12 | 22,215 |
| R6 | `8f43cc0893e571078945165989a1da749c3c35423ff50c3fbb7f0d38a6f3e452` | 12 | 20,787 |

Before dispatch, Phase A exposed an operational failure: the server can
return a complete, uncached final at a natural stop with no reasoning
count or trace. The educational runner records and charges that attempt as
unscorable, keeps the reasoning count unset and continues with the next
distinct case. The budget's reasoning number is the sum of measured
counts. The original verification rule and fail-closed decision remain in
force. Offline replay of the actual writer receipt confirmed this
difference. No reviewer inputs, scientific labels or prior receipts changed.

`python -B -m analysis.educational_reviewer_results finals --archive
"$ARCHIVE" --tokenizer "$TOKENIZER" --panel PROFILE` shows the submitted
finals, independent of parsing. Read these against the frozen case
expectations before running the `copies` command with `--out NEW_FILE`.
The second command authenticates the execution, links receipts and checks
exact copy application. Neither command substitutes for scientific grading.
