"""Exercise the native grammar with fixed replies on the 33 active originals. No inference."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from copy import deepcopy
import json
import os
from pathlib import Path
import resource
import subprocess
from tempfile import TemporaryDirectory
import time

from analysis.integrated_controls import TOPICS, adjustments
from analysis.integrated_revisions import historical_edits
from briefgen.contracts import canonical, digest, obj, read
from briefgen.reviewer_integrated import array, messages, schema_for
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import DIRECTORY, FILES
from scripts.research_q8_audit import upstream
from scripts.research_q8_capture import body, expected_text
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_integrated import baseline, originals
from scripts.research_q8_selection import station_tokenizer


PARSER = "5550568952501bec8aa672bee7e4f7b5f4a9c9e736dde36724c5921ebb5e2d03"
PROBE = "5082e1ae619c9caa3e06920a3bc950cb64e513bb724f51d398800024f0a426cf"


def grouped_schema(revision):
    """Keep alternatives small by grouping only the address and its authorized grounds."""
    groups = defaultdict(list)
    for loc in revision.targets:
        groups[tuple(sorted(revision.authorized(loc)))].append(loc)
    alternatives = [obj(address={"enum": locations}, grounds=array({"enum": list(ids)}) if ids else {"const": []})
                    for ids, locations in groups.items()]
    schema = schema_for(revision)
    item = schema["properties"]["findings"]["items"]
    fields = item["properties"]
    del fields["location"], fields["grounds"]
    fields["claim"] = {"anyOf": alternatives}
    item["required"] = ["claim", "reason"]
    return schema


def reply(items, grouped):
    """The server puts required members first, sorting required and optional names separately."""
    rows = []
    for item in items:
        row = deepcopy(item)
        loc, grounds, reason = (row.pop(k) for k in ("location", "grounds", "reason"))
        target = {"claim": {"address": loc, "grounds": grounds}} if grouped else {"grounds": grounds, "location": loc}
        if "add_evidence" in row:
            # The canonical request puts quote before source inside the nested object.
            row["add_evidence"] = [dict(sorted(cite.items())) for cite in row["add_evidence"]]
        rows.append({**target, "reason": reason, **dict(sorted(row.items()))})
    result = {"basis": "Fixture.", "findings": rows, "unresolved": []}
    return "fixture</think>```json\n" + json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n```"


def fixtures(pos, revision):
    """Vary one ground at a time. Placeholder replacements test only grammar membership."""
    yield "clear", [], "clear"
    edits = adjustments(pos, revision) if pos in TOPICS else historical_edits(pos, revision)
    if edits:
        yield "correction", edits, "correction"
    ids = sorted(revision.origins.keys() | revision.packet["checked_calculations"].keys())
    for loc in revision.targets:
        allowed = revision.authorized(loc)
        base = {"location": loc, "reason": "Test.", "replacement": "Text."}
        yield loc, [{**base, "grounds": []}], "empty"
        for key in ids:
            yield f"{loc}:{key}", [{**base, "grounds": [key]}], "bound" if key in allowed else "unbound"


def cases(archive, tokenizer):
    root, manifest, _ = baseline(archive)
    for ref, rev in originals(root, manifest, [("historical", i) for i in range(1, 34)]):
        pos = ref["position"]
        for grouped in (False, True):
            schema = grouped_schema(rev) if grouped else schema_for(rev)
            req = body(messages(rev), schema=schema)
            render = offline_render(tokenizer, req)
            tests = {name: (kind, reply(items, grouped)) for name, items, kind in fixtures(pos, rev)}
            yield f"{pos:02}/{'grouped' if grouped else 'original'}", req, render, tests


def probe(root, temp):
    """Reuse only the pinned vocabulary loader and singleton sampler, never any archived test inputs."""
    base = root / "reviewer-v8/reports-1214/baselines/native-parser"
    old = read(base / "attempt-01/settings.json")
    source = base / "check.cpp"
    code = "#include <cmath>\n" + source.read_text().replace(
        '        if (input.contains("fixture")) {', (base / "candidates.inc").read_text() +
        '\n        if (input.contains("fixture")) {')
    metadata = root / "models" / DIRECTORY / Path(FILES[0]["path"]).name
    lib = root / "runtime/tandem/bin"
    if (digest(old) != PARSER or digest(code) != PROBE or sha(metadata) != old["metadata_sha256"]
            or any(sha(f) != old["library_pins"][f.resolve().name] for f in lib.glob("lib*.so"))):
        raise ValueError("different parser, candidate tester, vocabulary or runtime")
    build = old["build"].copy()
    i = build.index(str(source))
    build[i:i + 1] = ["-x", "c++", "-", "-x", "none"]
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "LD_LIBRARY_PATH": f"{lib}:{root}/runtime/toolchain/lib"}
    exe = Path(temp) / "probe"
    subprocess.run([*build, "-o", exe], input=code.encode(), env=env, check=True)
    return subprocess.Popen([exe, metadata], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def measure(root, out):
    out.mkdir(mode=0o700)
    archive = root / "reviewer-v8"
    tokenizer = station_tokenizer(archive)
    start = time.monotonic()
    with TemporaryDirectory(dir=out) as d, probe(root, d) as native, (out / "rows.jsonl").open("xb") as stream:
        for name, req, render, tests in cases(archive, tokenizer):
            raw = {k: v for k, (_, v) in tests.items()}
            native.stdin.write(canonical({"wire": canonical(req).decode(), "cases": raw}) + b"\n")
            native.stdin.flush()
            parsed = json.loads(native.stdout.readline())
            if (parsed["prompt"] != expected_text(req, False) or digest(parsed["ids"]) != render["token_ids_sha256"]
                    or parsed["prefill"] != [128804, 128821] or parsed["candidates"].keys() != tests.keys()):
                raise ValueError(f"{name}: native prompt, tokenizer, prefix or cases changed")
            observed = {k: {"ids": digest(v["ids"]), "accepted": v["accepted"]}
                        for k, v in parsed["candidates"].items()}
            stream.write(canonical({"case": name, "request": digest(req), "render": render,
                                    "grammar": digest(parsed["grammar"]), "fixtures": digest(raw),
                                    "observed": observed}) + b"\n")
            stream.flush()
        native.stdin.close()
        if native.wait():
            raise ValueError("vocabulary probe failed")
    first_write(out / "measurement.json", {"parser": PARSER, "probe": PROBE, "script": sha(Path(__file__)),
                "rows": sha(out / "rows.jsonl"), "seconds": time.monotonic() - start,
                "peak_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                "model_calls": 0, "api_usd": 0, "qualification_credit": 0})
    return verify(archive, tokenizer, out)


def verify(archive, tokenizer, out):
    result = read(out / "measurement.json")
    if (result["rows"] != sha(out / "rows.jsonl") or result["script"] != sha(Path(__file__))
            or result["parser"] != PARSER or result["probe"] != PROBE):
        raise ValueError("different experiment or ledger")
    counts, prompts, tokens = defaultdict(Counter), defaultdict(list), 0
    with (out / "rows.jsonl").open() as stream:
        for line, (name, req, render, tests) in zip(stream, cases(archive, tokenizer), strict=True):
            row = json.loads(line)
            arm = name.split("/")[1]
            if (name != row["case"] or digest(req) != row["request"] or row["render"] != render
                    or row["fixtures"] != digest({k: v for k, (_, v) in tests.items()})
                    or row["observed"].keys() != tests.keys()):
                raise ValueError(f"{name}: changed input or test coverage")
            prompts[arm].append(render["tokens"])
            for key, (kind, value) in tests.items():
                ids = tokenizer.encode(value, add_special_tokens=False).ids + [1]
                obs = row["observed"][key]
                if digest(ids) != obs["ids"] or not 0 <= obs["accepted"] <= len(ids):
                    raise ValueError(f"{name}: inconsistent candidate tokens")
                counts[arm][kind + ("_allowed" if obs["accepted"] == len(ids) else "_blocked")] += 1
                tokens += len(ids)
    return {"counts": {k: dict(v) for k, v in counts.items()}, "candidate_tokens": tokens,
            "prompts": {k: {"sum": sum(v), "maximum": max(v)} for k, v in prompts.items()}, "run": digest(result)}


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--root", type=Path)
    source.add_argument("--archive", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--tokenizer", type=Path)
    args = cli.parse_args()
    if bool(args.archive) != bool(args.tokenizer):
        cli.error("--archive requires --tokenizer; --root uses the station tokenizer")
    if args.root:
        summary = measure(args.root, args.out)
        first_write(args.out / "summary.json", summary)
    else:
        summary = verify(args.archive, upstream(args.tokenizer), args.out)
        if read(args.out / "summary.json") != summary:
            raise ValueError("changed results")
    print(digest(summary), summary)
