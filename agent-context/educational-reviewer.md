# Phase B: educational review diagnostic

Execution baseline `f03a7cb`; independent branch root `5f4c98a`. See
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
workstation supervisor uses checkout `f03a7cb`, module `research_q8_integrated`,
worker name `1214-integrated-educational-r6` and the arguments
`--panel educational-r6 --pin PIN`. Use the matching name and pin for each
profile; replace the short Git revision with the full revision when checking
worktree and launch receipts. Collect first-attempt results from the
supervisor and replay with `--audit WORKER --pin PIN` against the mirrored
archive. Do not retry a previously reserved order.

| Profile | Frozen inventory pin | Live calls | Live input tokens |
|---|---|---:|---:|
| R0 | `cf9c8f99b26faa27121b1a3ac5375e5b8a6a13b4a4e766d43931ca9d57699ce6` | 5 | 9,055 |
| R1 | `796909caa2f0f96675b0dd71b29176821b58d8f1667d4a7d94569712924b5e7b` | 12 | 24,831 |
| R2 | `31c31b37c4073ea489204f34fe320aed150a7b8a8434945d8b67292be8997c08` | 12 | 25,371 |
| R3 | `4bb8d12f802e903d3ddc8ce0b4f3e650b42e5c73b90b55f8e5dcba6e7721d7cd` | 12 | 25,683 |
| R4 | `53dfa51229830680d9415956ba324939a00bf10030b6619fa1cd147ea11fa21b` | 12 | 23,631 |
| R5 | `6ea9a0af7a98da939dcdbe66549b81dbcad28c4ab66c600ca339bf2d1ad3c35c` | 12 | 22,215 |
| R6 | `35b6009ddb0108a82e7be29d530960179fec97b0732cb2def28da848a4c17d60` | 12 | 20,787 |

`python -B -m analysis.educational_reviewer_results finals --archive
"$ARCHIVE" --tokenizer "$TOKENIZER" --panel PROFILE` shows the submitted
finals, independent of parsing. Read these against the frozen case
expectations before running the `copies` command with `--out NEW_FILE`.
The second command authenticates the execution, links receipts and checks
exact copy application. Neither command substitutes for scientific grading.
