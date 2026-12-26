"""Compare two response contracts with identical scripted teaching changes, including explicit attribution."""
from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis.integrated_controls import TOPICS, adjustments, historical_edits
from analysis.integrated_packet_transport import fixtures
from analysis.integrated_revisions import fixture_answer
from briefgen.contracts import digest, read
from briefgen.review_bundle import bind, evaluate
from briefgen.reviewer_integrated import messages, schema_for
from scripts import research_q8_integrated as study
from scripts.research_q8_diagnostic_ledger import first_write


TRANSPORT_FILE = "integrated-packet-transport-v2.json"
TRANSPORT = "a49ee6062dc34538fc0199a91d9aa5923a24df712b21fcba57eca06dda6a18bc"


def size(revision, tokenizer, packet):
    inputs = messages(revision, packet_evidence=packet)
    schema = schema_for(revision, packet_evidence=packet)
    wire = study.body(inputs, schema=schema)
    policy, content = [len(tokenizer.encode(m["content"], add_special_tokens=False).ids) for m in inputs]
    return {"request": digest(wire), "tokens": study.offline_render(tokenizer, wire)["tokens"],
            "policy": policy, "input": content,
            "schema_bytes": len(json.dumps(schema, separators=(",", ":")).encode())}


def bound_actions(ref, revision, key, items):
    if ref["block"] == "historical":
        pos = ref["position"]
        return adjustments(pos, revision) if pos in TOPICS else historical_edits(pos, revision)
    actions = [dict(item, grounds=[]) for item in items]
    if ref["block"] == "transfer":
        additions = key["citations"]
    else:
        additions = {"facts/f2": ["s2"], "conclusion[0]": ["s2"]} if key["expected"] == "citation_repair" else {}
    for loc, ids in additions.items():
        action = next((x for x in actions if x["location"] == loc), None)
        if not action:
            action = {"location": loc, "grounds": [], "reason": "Supply the missing record."}
            actions.append(action)
        action["add_evidence"] = [{"source": s, "quote": revision.origins[s]} for s in ids]
    return actions


def measure(path, revision, actions, questions, tokenizer, *, packet):
    record = {"actions": len(actions), "tickets": int(bool(actions)),
              "grounds": 0 if packet else len(actions),
              "binding_only": sum("replacement" not in x and "calculation" not in x for x in actions),
              "attachments": sum(len(x.get("add_evidence", [])) for x in actions),
              "prompts": [size(revision, tokenizer, packet)]}
    if actions:
        bundle = read(path / "bundle.json")
        result, revised = evaluate(bundle, path / "retrieval", digest(bundle), fixture_answer(actions),
                                   execution=True, packet_evidence=packet)
        if not revised:
            raise ValueError(result["errors"])
        revision = bind(revised, path / "retrieval", packet_evidence=packet)
        record["prompts"].append(size(revision, tokenizer, packet))
        record["local"] = len(revision.local)
    if not questions:
        content = revision.content
        facts = [{k: v for k, v in row.items() if k != "evidence_ids"} for row in content["facts"]]
        record["lesson"] = digest({**content, "facts": facts})
    return record


def compare(archive, source, tokenizer):
    transport = read(archive / "reports-1214" / TRANSPORT_FILE)
    if digest(transport) != TRANSPORT:
        raise ValueError("changed packet transport")
    rows = {}
    with TemporaryDirectory() as bank:
        for ref, before, path, key, items, questions in fixtures(archive, source, Path(bank)):
            name = f'{ref["block"]}/{ref["position"]}'
            fixture = transport["cases"][name]
            bundle = read(path / "bundle.json")
            rev = bind(bundle, path / "retrieval")
            if digest(bundle) != key["bundle_sha256"] or rev.packet != before.packet:
                raise ValueError("different original")
            legacy = bound_actions(ref, rev, key, items)
            bound = measure(path, rev, legacy, questions, tokenizer, packet=False)
            supplied = bind(bundle, path / "retrieval", packet_evidence=True)
            packet = measure(path, supplied, items, questions, tokenizer, packet=True)
            if (bound.get("lesson") != packet.get("lesson")
                    or [p["request"] for p in packet["prompts"]] != [p["request"] for p in fixture["attempts"]]):
                raise ValueError("different teaching edits or packet prompts")
            rows[name] = {"bound": bound, "packet": packet}
    return {"fixtures": TRANSPORT, "cases": rows, "model_calls": 0, "qualification_credit": 0,
            "interpretation": "Same scripted teaching edits, including both library answers. Use the original "
                              "attachment rules in the bound condition and verified web source details in the "
                              "packet condition. Re-review each changed copy."}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("archive", "source", "tokenizer", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.archive, args.source, study.upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, result)
    if read(args.out) != result:
        raise ValueError("comparison changed")
    print(digest(result))
    for arm in ("bound", "packet"):
        cases = [row[arm] for row in result["cases"].values()]
        print(arm, {key: sum(r.get(key, 0) for r in cases)
                    for key in ("actions", "binding_only", "attachments", "grounds", "tickets", "local")},
              "tokens", sum(p["tokens"] for r in cases for p in r["prompts"]))
