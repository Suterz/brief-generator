# brief-generator

Prepare a sourced educational explanation for an independent storyteller:

```sh
python -m pip install -r requirements.txt
python -m briefgen prepare examples/shadow.json --out /path/to/private/run
```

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
