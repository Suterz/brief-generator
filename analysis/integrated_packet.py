"""Offline packet-evidence comparison. No inference, rewritten receipts, or new grades."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

from analysis.integrated_controls import TOPICS, adjustments
from analysis.integrated_pair import ARMS
from analysis.integrated_revisions import fixture_answer, historical_edits
from briefgen.contracts import canonical, digest, read
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import PACKET, decide, messages, schema_for
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_q8_diagnostic_ledger import first_write


PAIR = "5f42090290f2589f464482a29cfc2255fd6bb882b3a5c710cd13862ab41b53bf"


def compare(revision, tokenizer):
    """Isolate generated bindings from the original brief, plan and source material."""
    old, new = messages(revision), messages(revision, packet_evidence=True)
    expected = json.loads(old[1]["content"])
    mapping = expected.pop("citation_map")
    del expected["evidence_rule"]
    expected["locations"] = {loc: {k: v for k, v in row.items() if k == "starts"}
                             for loc, row in mapping.items()}
    if revision.local:
        expected["statement_citations"] = {loc: row["sources"] for loc, row in revision.local.items()}
    if json.loads(new[1]["content"]) != expected or expected["locations"].keys() != revision.targets.keys():
        raise ValueError("lesson, plan, evidence, address or sentence start changed")
    ids = revision.origins.keys()
    cited = {k for f in revision.content["facts"] for k in f["evidence_ids"]}
    counts = dict(locations=len(mapping), local=len(revision.local), sources=len(ids),
                  passages=len(revision.packet["retained_excerpts"]), outside_facts=len(ids - cited),
                  calculations=len(revision.content["derivations"]),
                  restricted=sum(bool(ids - revision.authorized(loc)) for loc in mapping),
                  eligible_pairs=sum(len(ids & revision.authorized(loc)) for loc in mapping),
                  additional_pairs=sum(len(ids - revision.authorized(loc)) for loc in mapping))
    # Sizing alternative only: remove draft source hints as well. Do not change
    # any operand or example origins. Keep this projection out of dispatch.
    hidden = deepcopy(new)
    data = json.loads(hidden[1]["content"])
    data.pop("statement_citations", None)
    for fact in data["complete_brief"]["facts"]:
        del fact["evidence_ids"]
    hidden[1]["content"] = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    variants = {}
    for key, prompt in (("original", old), ("packet", new), ("hidden", hidden)):
        schema = schema_for(revision, packet_evidence=key != "original")
        wire = study.body(prompt, schema=schema)
        render = study.offline_render(tokenizer, wire)
        variants[key] = {**render, "request_sha256": digest(wire)}
    return {"revision": revision.revision, "counts": counts, **variants}


def replay(revision, text, decision, *, comparisons):
    """Remove only the grounds field from old text actions. Never reinterpret the substance."""
    options = dict(execution=decision["execution"], comparisons=comparisons)
    if decide(revision, text, **options) != decision:
        raise ValueError("changed original decision")
    parsed = json.loads(text)
    for item in parsed["findings"]:
        if set(item) != {"location", "grounds", "reason", "replacement"}:
            raise ValueError("expected only text corrections")
        del item["grounds"]
    result = decide(revision, canonical(parsed).decode(), packet_evidence=True, **options)
    if (result["basis"] != decision["basis"] or result["unresolved"] != decision["unresolved"]
            or [r["submitted"] for r in result["items"]] != parsed["findings"]
            or result.get("candidate") != decision.get("candidate")):
        raise ValueError("changed substantive answer or resulting copy")
    return {"original": decision["decision"], "projected": result["decision"],
            "before": digest(decision), "after": digest(result),
            "invalid_before": sum(not r["valid"] for r in decision["items"]),
            "invalid_after": sum(not r["valid"] for r in result["items"]),
            "proposals": len(result["items"]), "questions": len(result["unresolved"])}


def preflight(archive, tokenizer):
    root, manifest, _ = study.baseline(archive)
    cases, copies = {}, {}
    for block, size in (("historical", 33), ("matched", 18), ("development", 40),
                        ("premises-437", 16), ("transfer", 26)):
        positions = [(block, i) for i in range(1, size + 1)]
        inputs = study.authored(root, positions) if block == "transfer" else study.originals(root, manifest, positions)
        for ref, rev in inputs:
            pos = ref["position"]
            cases[f"{block}/{pos}"] = compare(rev, tokenizer)
            if block == "historical":
                edits = adjustments(pos, rev) if pos in TOPICS else historical_edits(pos, rev)
                if edits:
                    result = decide(rev, fixture_answer(edits), execution=True)
                    copies[str(pos)] = compare(Revision(result["candidate"]["packet"]), tokenizer)
    pair = read(root.parent / "integrated-pair-v1.json")
    if digest(pair) != PAIR or len(cases) != 133 or len(copies) != 13:
        raise ValueError("unexpected panel or readings")
    inv, jobs, _ = study.prepare(archive, tokenizer, "science-packet")
    projection = {}
    for label, (_, revision) in jobs.items():
        row = pair["cases"][label]
        source = row["source"]
        entry = cases[f'{source["block"]}/{source["position"]}']
        if (source != inv["sources"][label] or entry["original"]["request_sha256"] != row["science"]["request"]
                or entry["packet"] != inv["renders"][label]):
            raise ValueError("different order, input or render")
        projection[label] = {}
        for arm, version in ARMS.items():
            worker = archive / f"q8-1214-integrated-{arm}-{version[:7]}/panel"
            path, = worker.glob(f"session-*/{label}.response.json")
            final = read(path)["choices"][0]["message"]["content"]
            saved = read(path.parent / f"{label}.decision.json")
            if digest(final) != row[arm]["original"] or digest(saved) != row[arm]["decision"]:
                raise ValueError("changed science submission")
            projection[label][arm] = replay(revision, final, saved, comparisons=arm == "science-relations")
    return {"code": sha(Path(__file__)), "policy": PACKET, "pair": PAIR, "cases": cases, "copies": copies,
            "projection": projection, "pin": digest(inv), "order": study.request_order(inv),
            "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "tokenizer", "out"):
        cli.add_argument("--" + arg, type=Path, required=True)
    args = cli.parse_args()
    result = preflight(args.archive, study.upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, result)
    if read(args.out) != result:
        raise ValueError("packet comparison changed")
    print(digest(result), result["pin"], result["order"])
    for group in ("cases", "copies"):
        totals = Counter()
        rows = result[group].values()
        for row in rows:
            totals.update(row["counts"])
            totals.update({k: row[k]["tokens"] for k in ("original", "packet", "hidden")})
        print(group, len(rows), dict(totals), "largest", max(r["packet"]["tokens"] for r in rows))
    print(Counter((r["original"], r["projected"]) for pair in result["projection"].values() for r in pair.values()))
