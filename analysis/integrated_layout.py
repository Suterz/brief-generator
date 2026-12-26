"""Check that a lesson-first request recovers the original revision, including authoring links."""
import argparse
from collections import Counter
import json
from pathlib import Path

from analysis.integrated_controls import TOPICS, adjustments
from analysis.integrated_revisions import fixture_answer, historical_edits
from briefgen.contracts import digest, read
from briefgen.review_revision import Revision, inventory, origins_for
from briefgen.reviewer_integrated import decide, messages, schema_for
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_benchmark_scope import check_active_request
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_json_repair import distinct_members, invalid_constant


def recover(user):
    """Read the wire message without using the original packet to fill in missing values."""
    check_active_request([user])
    data = json.loads(user["content"], object_pairs_hook=distinct_members, parse_constant=invalid_constant)
    brief = data["complete_brief"]
    if (user["role"] != "user" or list(data)[:3] != ["original_request", "complete_brief", "authoring_record"]
            or list(brief)[:3] != ["introduction", "steps", "conclusion"]):
        raise ValueError("unexpected reading order")
    record = data.pop("authoring_record")
    data["assignment"] = record.pop("assignment")
    links = record.pop("declared_links")
    for section, content in brief.items():
        if content is None or section == "derivations":
            continue
        for i, row in enumerate(content if isinstance(content, list) else [content]):
            address = section
            if isinstance(content, list):
                address += "/" + (row["id"] if section == "facts" else str(i))
            extra = links.pop(address, None)
            if not extra or extra.keys() & row.keys():
                raise ValueError(f"{address}: missing links or conflicting assertions")
            row.update(extra)

    targets, _, _, _ = inventory(brief, origins_for(data), {})
    sources = record.pop("statement_citations", {})
    if links or record or sources.keys() - targets.keys():
        raise ValueError("unassigned authoring data")
    if sources:
        data["local_evidence"] = {k: {"target_sha256": targets[k].identity(k), "sources": ids}
                                  for k, ids in sources.items()}
    for loc, binding in data["citation_map"].items():
        if loc not in targets:
            raise ValueError("unknown location")
        target = targets[loc]
        if target.end is not None and binding.pop("starts", None) != " ".join(target.value.split()[:5]):
            raise ValueError(f"{loc}: incorrect sentence start")
        for kind in ("direct", "via_declared_prerequisites", "checked_arithmetic"):
            binding.setdefault(kind, [])
    return Revision(data)


def compare(rev, tokenizer):
    original = messages(rev)
    reordered = messages(rev, lesson_first=True)
    copy = recover(reordered[1])
    if (copy.revision != rev.revision or copy.targets != rev.targets or copy.packet != rev.packet
            or original[0] != reordered[0] or messages(rev, comparisons=True, lesson_first=True)[1] != reordered[1]
            or json.loads(original[1]["content"])["citation_map"] != json.loads(reordered[1]["content"])["citation_map"]):
        raise ValueError("changed lesson, evidence, policy or addresses")
    row = {"revision": rev.revision, "locations": len(rev.targets), "local": len(rev.local)}
    for name, request in (("original", original), ("lesson_first", reordered)):
        wire = study.body(request, schema=schema_for(rev))
        row[name] = {**study.offline_render(tokenizer, wire), "request_sha256": digest(wire)}
    return row


def preflight(archive, tokenizer):
    root, manifest, _ = study.baseline(archive)
    cases, copies = {}, {}
    for block, size in (("historical", 33), ("matched", 18), ("development", 40), ("premises-437", 16),
                        ("transfer", 26)):
        positions = [(block, i) for i in range(1, size + 1)]
        inputs = study.authored(root, positions) if block == "transfer" else study.originals(root, manifest, positions)
        for ref, rev in inputs:
            pos = ref["position"]
            cases[f"{block}/{pos}"] = compare(rev, tokenizer)
            if block == "historical":
                actions = adjustments(pos, rev) if pos in TOPICS else historical_edits(pos, rev)
                if actions:
                    result = decide(rev, fixture_answer(actions), execution=True)
                    copies[str(pos)] = compare(Revision(result["candidate"]["packet"]), tokenizer)
    screen = [cases[f"{b}/{n}"] for b, n in study.PANELS["science"][2]]
    order = {name: digest([row[name]["request_sha256"] for row in screen]) for name in ("original", "lesson_first")}
    if order["original"] != study.INITIAL_REQUESTS or len(cases) != 133 or len(copies) != 13:
        raise ValueError("unexpected initial requests or coverage")
    return {"cases": cases, "copies": copies, "science_order": order, "code": sha(Path(__file__)),
            "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "tokenizer", "out"):
        cli.add_argument("--" + arg, type=Path, required=True)
    args = cli.parse_args()
    report = preflight(args.archive, study.upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, report)
    if read(args.out) != report:
        raise ValueError("presentation results differ")
    print(digest(report), report["science_order"])
    for group in ("cases", "copies"):
        rows = report[group].values()
        totals = Counter()
        for row in rows:
            totals.update(locations=row["locations"], local=row["local"], original=row["original"]["tokens"],
                          lesson_first=row["lesson_first"]["tokens"])
        print(group, len(rows), dict(totals), "largest", max(row["lesson_first"]["tokens"] for row in rows))
