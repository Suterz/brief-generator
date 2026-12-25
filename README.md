# brief-generator

Prepare a sourced educational explanation for an independent storyteller:

```sh
python -m pip install -r requirements.txt
python -m briefgen prepare examples/shadow.json --out /path/to/private/run
```

### Staging: DeepSeek public-web research

From the staging web checkout on the workstation:

```sh
python -m briefgen prepare request.json --web --out /path/to/new/private/run
```

The input is a `TopicRequest/1` JSON file, or caller notes with `--text`.
`--web` selects the verified DeepSeek V4.1 Flash IQ2_XS/Engram checkpoint
and tandem runtime from `--tandem-root` (by default the workstation's
`quality-30` directory). It uses one warm server for the brief. It does
not use the `--runtime` or `--weights` overrides from the historical path.

The browser uses Brave when a key is present, otherwise DuckDuckGo Lite;
Wikimedia provides a fallback when a query returns no eligible results.
The providers can rate-limit or refuse requests, and the worker records
these failures. Public HTTPS pages are vetted at connection and redirect
time. A result's eligibility to open is not a judgment that it is a
credible source. Research receipts keep the actual result list, accessed
text, retained spans, and writer/checker packets.

Run a provider and reading smoke test without loading the model:

```sh
python -m briefgen probe-web 'wind barb speed direction station model' --out /path/to/new/probe
```

For the staging storyteller checkout with `brief-intake`, use
`storygen.py brief-intake /path/to/run/bundle.json --model mistral-small --out /path/to/run/intake`
with this brief checkout on `PYTHONPATH`. This invokes the regular
sourced-brief gate and does not submit media.

On the staging workstation `bash scripts/staged-web-brief.sh request.json
/path/to/run` runs both steps with the pinned local profiles. Add `--text`
for informal caller notes. `terminal.json` is brief generation;
`intake/intake-outcome.json` is the storyteller's decision.

Web jobs allow at most three content repairs across the brief and story.
Set `BRIEFGEN_REPAIR_LIMIT` to 0–3 to lower the allowance and
`BRIEFGEN_REPAIR_LEDGER` to share an existing job ledger. Otherwise the
job uses `repair-ledger.sqlite3` under its output directory. Keep the job
directory, ledger, reviewer and settings intact through handoff or resume.
An intake return needs the prior stage's recorded budget. Importing a
legacy draft for a new review does not transfer an old approval.

For informal caller notes use `prepare notes.txt --text`. The public
storyteller command accepts the same notes with `run notes.txt --topic-request`.
The original notes and the normalized assignment are both retained.

Run from this checkout (or include it on `PYTHONPATH`). The default model,
llama.cpp binary, and shared GPU lease are the established workstation pins;
override them with `--weights`, `--runtime` and `--lease`.

The three phases have separate skills and receipts: `evaluate` accepts an
assignment, `research` opens source documents and freezes an evidence pack,
and `synthesize` makes and checks a readable content brief. The accepted
`bundle.json` is not a storyboard. Retain the run directory privately: it
contains original inputs, model responses, source passages and snapshots.
Read `explanation.md` for the accepted explanation, term definitions, worked
example origin, and the source or derivation behind each essential step.

The broker uses Crossref, Wikimedia and publisher indexes for discovery. Configure an identifying
`DAILY_HTTP_AGENT` and a JSON `DAILY_PUBLISHERS` mapping of allowed HTTPS
publication hosts to names. `BRAVE_SEARCH_API_KEY` optionally adds broad
search; its token stays in the broker environment. `BRIEFGEN_BROKER` may point
to an executable that implements `provider|document argument snapshot-dir`,
with a JSON response. Discovery results are leads, not approved passages.
Opening evidence is mandatory even for a caller-rich request.
`BRIEFGEN_INDEX_HOSTS` optionally lists allowed publisher hosts whose public
sitemaps should be searched for relevant pages. No direct article URL is seeded
by publisher-index discovery. A resumed run must also pass live checks.
To isolate a worker, run `python -m briefgen.broker SOCKET PRIVATE_RUN_ROOT`
outside its network namespace and set `BRIEFGEN_BROKER_SOCKET=SOCKET` inside.

Initial staging handles structured English requests. The broker opens bounded
HTML, text and PDFs; PDF uses `pdftotext` (Poppler). No publishing or renderer
is run by this package.
