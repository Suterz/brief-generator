# R4 repeatability · Stage 0 and A

## Stage A — panel 1 dispatched

The Phase B R4 audit reproduced `3cf8676f…2094` (12 first reviews,
7,404.565 model seconds, 7,445.566 serving seconds, $0). The two continuation
audits and their consolidated report reproduced `727b65fc…125ad`. All 486
offline tests passed on both hosts. The new tests distinguish a ticket-free
original acceptance, a fresh review after ticket three, changed seeds,
uncertain reservations, and a consequential applied regression despite a
sound terminal lesson.

Execution commit `b19cd98efe9e3c5ca37e7bb4512c1fbe9447cfad`; prospective
inventory `d6b94936333a9305f41200168f58dd68b9d0b3345a55249e28dd666e918577cb`,
matched on both hosts. Workstation `q8-1214-r4-repeat-a01-b19cd98` launched
panel 1 at seed 437 and reserved the original folding brief first. This
panel is capped at eight serving hours. The other five panels are gated
by independent readings; the launch is not evidence of a scientific pass.

## Stage 0 — fresh starts and registered execution

The historical result is 12/12 sound terminal lessons, 7/7 consequential
defects resolved, 6/7 repaired initially and no known false acceptance.
This study asks whether that result survives fresh original inputs across
three seeds, each in forward and reverse order. Only Stage A is authorized.
Both holdouts and the retired acoustic benchmark stay outside execution.

The original request builder now accepts an explicit seed; default 437 is
unchanged. The same session/authentication and ordered deterministic
application code serves both historical replay and the fresh runner. A fresh
trajectory begins with review one and an empty ledger. Stage A withholds on
unresolved evidence; the research-only acquisition adapter belongs to Stage B.
The new supervisor selects the exact installed Q8 runtime through the research
runner and uses no public authoring or release route.

Reproduction from a clean checkout, with `ARCHIVE`, `TOKENIZER` and
`PYTHONPATH` set to the existing local fixtures and tokenizer installation:

```sh
python -B -m unittest discover -q
python -B -m analysis.r4_continuation_results audit --archive "$ARCHIVE" \
  --tokenizer "$TOKENIZER" q8-1214-r4-folding-0625691 q8-1214-r4-remaining-0625691
python -B -m scripts.research_q8_r4_repeatability --archive "$ARCHIVE" \
  --tokenizer "$TOKENIZER"
```

The old consolidated report must reproduce as `727b65fc…125ad`. Check the
same prospective Stage A inventory pin on the workstation with `--root`
instead of the local archive and tokenizer options. From that exact clean
checkout, using the workstation interpreter:

```sh
python -B -m scripts.research_q8_r4_station start --root "$ROOT" \
  --worker "$WORKER" --panel "$PANEL" --pin "$PIN"
python -B -m scripts.research_q8_r4_station wait --root "$ROOT" --worker "$WORKER"
```

The `start` command uses a new worker name beginning `q8-1214-r4-repeat-`.
Disconnecting the observer does not stop or restart the worker. Mirror both
the worker and shared `r4-repeatability-v1` journal, then checksum them against
the workstation. Use the analysis module `analysis.r4_repeatability` with
`finals`, `terminal`, `copies` or `score`. Inspect finals before parsed
decisions; terminal mode hides R4's decisions. Supply an independently
written assessment with `--panel "$PANEL" --pin "$PIN" --assess FILE`
to the campaign runner, then transfer the hash-bound assessment to the
workstation. The next panel independently replays and verifies earlier
panels and their assessments. A negative assessment cannot advance the
unchanged campaign.

Recovery starts by checking the original worker identity and receipts. If a
worker is active, reattach. If the worker stopped between settled calls, use
a new worker name for the same panel and pin only after verifying the GPU and
leases are free. Verified settled calls are replayed. An uncertain reservation
halts the runner without redispatch. Preserve the worker logs and original
reservation. No modifications or approvals may be substituted for missing
fresh reviews.
