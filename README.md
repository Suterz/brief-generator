# brief-generator

Prepare a sourced educational explanation for an independent storyteller:

```sh
python -m pip install -r requirements.txt
python -m briefgen prepare examples/shadow.json --out /path/to/private/run
```

Run from this checkout (or include it on `PYTHONPATH`). The default model,
llama.cpp binary, and shared GPU lease are the established workstation pins;
override them with `--weights`, `--runtime` and `--lease`.

The three phases have separate skills and receipts: `evaluate` accepts an
assignment, `research` opens source documents and freezes an evidence pack,
and `synthesize` makes and checks a readable content brief. The accepted
`bundle.json` is not a storyboard. Retain the run directory privately: it
contains original inputs, model responses, source passages and snapshots.

The broker uses Crossref and Wikimedia for discovery. Configure an identifying
`DAILY_HTTP_AGENT` and a JSON `DAILY_PUBLISHERS` mapping of allowed HTTPS
publication hosts to names. `BRAVE_SEARCH_API_KEY` optionally adds broad
search; its token stays in the broker environment. `BRIEFGEN_BROKER` may point
to an executable that implements `provider|document argument snapshot-dir`,
with a JSON response. Discovery results are leads, not approved passages.
Opening evidence is mandatory even for a caller-rich request.

Initial staging handles structured English requests. The broker retains the
bounded HTML/text transport; PDF and a runtime Unix-socket deployment need
separate qualification. No publishing or renderer is run by this package.
