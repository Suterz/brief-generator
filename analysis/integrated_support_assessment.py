"""Prospective support keys and evidence sensitivity. Never imported by a reviewer."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis.integrated_assessment import exact_copy, obligations, receipt_identity, score, target_options
from analysis.integrated_layout import compare
from analysis.integrated_revisions import authenticated_key
from analysis.integrated_support import ANSWER
from analysis.integrated_transport import fixture_input
from briefgen.contracts import digest, read
from briefgen.repair_budget import ENVIRONMENT_KEY
from briefgen.review_bundle import bind, read_packet_trial
from briefgen.reviewer_integrated import PACKET, decide, messages, schema_for
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_benchmark_scope import check_active_key
from scripts.research_integrated_workflow import trial
from scripts.research_q8_diagnostic_ledger import first_write


SUPPORT = "4e3d8fcb580ac06431f273d29badeabcf0556293fced3a3e352ab17993a4b336"
LAYOUT = "0c35a16991fda2820ea89a6d7157746cbaa6fe59d8e1f521965f589a71a8bb72"
RUBRIC = study.RUBRIC.with_name("packet-support.md")
LIBRARY = "What reference supports the stated library closing day?"


def assessment(ref, rev, key):
    """Keep the original grading contract and the new one in distinct fields."""
    block, position = ref["block"], ref["position"]
    known = ((block, position) in study.PANELS["citations"][2] or
             (block, position) in study.PANELS["transfer"][2])
    if not known and block != "support":
        raise ValueError("outside the prospective support study")
    original = obligations(key)
    edits = [loc for loc, item in original.items() if item["material"]]
    alternatives = list(key.get("alternative_locations", []))
    library = block == "development" and position in (3, 20)
    if library != (rev.packet["original_request"]["question"] == LIBRARY):
        raise ValueError("unexpected attribution task")
    if library:
        edits = [ANSWER]
        alternatives = ["steps/0[0]", "introduction[0]"]
    expected = ("withhold" if key["expected"] == "withhold" else "material_correction" if edits else "accept")
    packet = {"expected": expected, "material": edits, "citations": {}, "alternative_locations": alternatives}
    if (any(set(option) - rev.targets.keys() for option in target_options(packet))
            or any(set(item["sources"]) - rev.origins.keys() for item in original.values())
            or not known and (original != obligations(packet) or expected != key["expected"])):
        raise ValueError("inconsistent evidence, locations or prospective label")
    return {"input_key": digest(key), "attribution": library or key.get("subject") == "kiln",
            "prior": {"expected": key["expected"], "required": original} if known else None, "packet": packet}


def grade(record, case, reading):
    """Use only on an authenticated case and independently linked reading for the prospective request."""
    _, ref, rev, text, decision, audit, identity = case
    rendering = record["rendering"]
    source = {**record["source"], "revision": rendering["revision"]}
    if (ref != source or rev.revision != source["revision"] or decision.get("evidence_policy") != PACKET
            or identity != receipt_identity(ref, audit, decision)
            or audit["request_sha256"] not in {rendering[k]["request_sha256"] for k in ("original", "lesson_first")}):
        raise ValueError("not a prospective review of this input")
    result = score(rev, record["packet"], audit, text, decision, reading, identity)
    return {"source": ref, "input_key": record["input_key"], "prior": record["prior"],
            "attribution": record["attribution"], "evidence_policy": PACKET, **result}


def authored(folder, pin):
    """Read the assessment material separately from each bound learner input."""
    manifest = read(folder / "manifest.json")
    if digest(manifest) != pin or not manifest["unsealed"] or manifest["qualification_credit"]:
        raise ValueError("different authored panel")
    keys, packets = (read(folder / name) for name in ("grading-key.json", "packets.json"))
    check_active_key(keys)
    if digest(keys) != manifest["keys"] or digest(packets) != manifest["inputs"] or keys.keys() != packets.keys():
        raise ValueError("changed questions or grades")
    block = "transfer" if pin == study.TRANSFER else "support"
    for i, name in enumerate(sorted(packets), 1):
        path = folder / "bundles" / name
        bundle = read(path / "bundle.json")
        rev = bind(bundle, path / "retrieval")
        if (name != f"sample-{i:02}" or digest(bundle) != keys[name]["bundle_sha256"]
                or rev.packet != packets[name]):
            raise ValueError("the graded brief differs from the authored input")
        yield {"block": block, "position": i, "case": name, "original_sha256": rev.revision}, rev, keys[name], path


def views(rev):
    """Group indistinguishable inputs. These projections are never sent to a model."""
    full = json.loads(messages(rev, packet_evidence=True)[1]["content"])
    stripped = deepcopy(full)
    stripped.pop("material_roles")
    for item in stripped["original_request"]["material"]:
        item.pop("status")
    selected = {source for loc in rev.targets for source in rev.authorized(loc)}
    limited = [p for p in full["retained_excerpts"] if p["id"] in selected]
    lesson = {k: v for k, v in full["original_request"].items() if k != "material"}
    return {"full": digest(full), "without_status": digest(stripped),
            "linked_excerpts_only": digest({**full, "retained_excerpts": limited}),
            "lesson_and_task": digest([lesson, rev.content])}


def ceilings(records):
    """Best possible disposition count for a deterministic rule on each projection."""
    result = {}
    for view in next(iter(records.values()))["views"]:
        groups = defaultdict(Counter)
        for item in records.values():
            groups[item["views"][view]][item["packet"]["expected"]] += 1
        result[view] = {"distinct": len(groups), "conflicting": sum(len(g) > 1 for g in groups.values()),
                        "maximum": sum(max(g.values()) for g in groups.values())}
    return result


def scripted(path, rev, key):
    """Check handoff behavior with supplied judgments. Measure no model quality."""
    if ENVIRONMENT_KEY in os.environ:
        raise ValueError("support exercises require disposable ledgers")
    replacements = {
        "changed": "Enter 84 g for the dry sample in tray B.",
        "misleading-lead": "Enter 84 g for the dry sample in tray B.",
        "misattributed": "The workshop card gives a measured peak of 980 °C for tile J.",
        "wrong-peak": "The kiln log gives a measured peak of 920 °C for tile J.",
    }
    items = [{"location": loc, "replacement": replacements[key["variant"]], "reason": key["basis"]}
             for loc in key["material"]]
    question = ("Which record gives the measured peak for tile J, and what temperature does it report?"
                if key["subject"] == "kiln" else "What is the verified final balance reading for tray B?")
    if key["variant"] == "conflict":
        question = "Which of the conflicting final readings for tray B is correct?"
    questions = [question] if key["expected"] == "withhold" else []

    def respond(label, inputs, schema, token):
        answer = {"basis": key["basis"] if label == "review-01" else "The revised answer matches the record.",
                  "findings": items if label == "review-01" else [], "unresolved": questions}
        return {"token": token, "execution": True, "id": label, "final": json.dumps(answer)}

    with TemporaryDirectory() as job:
        tmp = Path(job)
        bundle, retrieval = fixture_input(tmp, read(path / "bundle.json"), path / "retrieval", rev.revision)
        out = tmp / "trial"
        report = trial(bundle, retrieval, out, respond, packet_evidence=True)
        initial = read(out / "review-01/decision.json")
        if (initial["decision"] != key["expected"] or not exact_copy(rev, initial, key)
                or report["status"] != ("withhold" if questions else "accept")
                or len(report["history"]) != 1 + len(items) or len(report["repair_history"]) != len(items)):
            raise ValueError("different scripted outcome, revision or charge")
        result = {"first": digest(initial), "reviews": len(report["history"]), "tickets": len(items)}
        if questions:
            if (out / "bundle.json").exists() or (out / "explanation.md").exists():
                raise ValueError("released a missing or disputed reading")
            return result
        accepted, _ = read_packet_trial(read(out / "bundle.json"), out)
        displayed = (out / "explanation.md").read_text()
        if (accepted["evidence"] != bundle["evidence"] or accepted["request"] != bundle["request"]
                or any(f"`{k}`:" not in displayed or v not in displayed for k, v in rev.origins.items())
                or any(f"`{k}`:" in displayed for k in rev.packet["material_roles"] if k not in rev.origins)
                or accepted["brief"]["content"]["conclusion"]["explanation"] not in displayed):
            raise ValueError("incomplete records, incorrect role or missing answer")
        return {**result, "accepted": digest(accepted), "display": sha(out / "explanation.md")}


def preflight(archive, tokenizer):
    root, manifest, _ = study.baseline(archive)
    layout = read(root.parent / "integrated-packet-layout-v1.json")
    if digest(layout) != LAYOUT:
        raise ValueError("different original lessons")
    keys = {block: authenticated_key(root, manifest, block) for block in ("matched", "development")}
    references = ((ref, rev, keys[ref["block"]][ref["case"]], None)
                  for ref, rev in study.originals(root, manifest, study.PANELS["citations"][2]))
    panels = {}
    for name, inputs in (("citations", references), ("support", authored(root.parent / "integrated-support-v1", SUPPORT)),
                         ("transfer", authored(root.parent / "integrated-transfer-v1", study.TRANSFER))):
        records = {}
        for ref, rev, key, path in inputs:
            label = f'{ref["block"]}/{ref["position"]}'
            rendering = compare(rev, tokenizer, packet_evidence=True)
            if name != "support" and rendering != layout["cases"][label]:
                raise ValueError("original prompt changed")
            wire = study.body(messages(rev), schema=schema_for(rev))
            blank = json.dumps({"basis": "Scripted approval.", "findings": [], "unresolved": []})
            row = records[label] = {
                **assessment(ref, rev, key), "source": ref, "rendering": rendering, "views": views(rev),
                "bound_tokens": study.offline_render(tokenizer, wire)["tokens"],
                "blanket_decision": decide(rev, blank, execution=True, packet_evidence=True)["decision"],
            }
            if name == "support":
                row["scripted"] = scripted(path, rev, key)
        if len({r["views"]["full"] for r in records.values()}) != len(records):
            raise ValueError("two different evidence cases collapsed into one request")
        panels[name] = {"cases": records, "ceilings": ceilings(records)}
    return {"policy": PACKET, "code": sha(Path(__file__)), "rubric": sha(RUBRIC),
            "inputs": [study.BASE, SUPPORT, study.TRANSFER], "panels": panels,
            "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ("archive", "tokenizer", "out"):
        cli.add_argument("--" + field, type=Path, required=True)
    args = cli.parse_args()
    result = preflight(args.archive, study.upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, result)
    if result != read(args.out):
        raise ValueError("different support comparison")
    print(digest(result))
    for name, record in result["panels"].items():
        rows = record["cases"].values()
        print(name, len(rows), Counter(r["packet"]["expected"] for r in rows), record["ceilings"])
