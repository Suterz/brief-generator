"""Offline independent assessment. Run with the generating checkout first on sys.path.

`finals` exposes only submitted answers. `revisions` checks each independent
reading before exposing the resulting changes. `score` verifies that only
the recording-fidelity assessment was added after that inspection.
The generator imports none of this module or its keys.
"""
import argparse
from collections import Counter
from copy import deepcopy
import csv
import json
from pathlib import Path

from briefgen.contracts import digest, read
from briefgen.review_revision import Revision, get
from briefgen.runtime import sha
from scripts import research_q8_integrated as experiment
from scripts.research_benchmark_scope import check_active_key
from scripts.research_fixed_findings import resolve_witness
from scripts.research_q8_audit import upstream
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_json_repair import distinct_members, invalid_constant
from scripts.research_q8_scoring import PROJECTION_MAP, SIMPLE, required


AXES = ("execution", "schema", "structural", "science", "grounded", "educational", "preserved",
        "faithful", "matched", "targets", "repair", "restraint", "strict")
FLAGS = ("premises", "compatible", "evidence", "educational", "preserved")
QUALITIES = ("sufficient", "insufficient", "unnecessary", "editorial", "incomplete")


def raw(text):
    try:
        value = json.loads(text, object_pairs_hook=distinct_members, parse_constant=invalid_constant)
    except (ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def proposals(answer):
    items = answer.get("findings")
    return items if isinstance(items, list) else []


def action_shape(item):
    if not isinstance(item, dict) or not isinstance(item.get("location"), str):
        return None
    sources = item.get("add_evidence", [])
    if not isinstance(sources, list) or any(not isinstance(row, dict)
            or not isinstance(row.get("source"), str) for row in sources):
        return None
    return {"material": "replacement" in item or "calculation" in item,
            "sources": sorted(r["source"] for r in sources)}


def obligations(key):
    """Preserve v3 obligations and count new independently asserting fields separately."""
    if "alternative_locations" in key:
        citations, edits = key["citations"], set(key["material"])
        return {loc: {"material": loc in edits, "sources": sorted(citations.get(loc, []))}
                for loc in sorted(edits | citations.keys())}
    legacy = required(key)
    expanded = {}
    if key.get("topic") == "28" and key["expected"] == "citation_repair":
        expanded["terms/2"] = ["d5-4-58"]
    return {loc: {"material": not refs, "sources": refs} for loc, refs in {**legacy, **expanded}.items()}


def target_options(key):
    wanted = obligations(key)
    choices = [wanted]
    for loc in key.get("alternative_locations", []):
        if len(wanted) != 1 or key["expected"] != "material_correction":
            raise ValueError("an alternate address must replace exactly one teaching link")
        choices.append({loc: next(iter(wanted.values()))})
    return choices


def receipt_identity(source, audit, decision):
    return digest({"source": source, "response_sha256": audit["response_sha256"],
                   "final_sha256": audit["final_sha256"], "decision_sha256": digest(decision)})


def verify_reading(reading, identity, final_sha256, items, execution):
    if (reading["identity"] != identity or reading.get("final_sha256") != final_sha256
            or not reading["basis"].strip()
            or reading["science"] not in {"correct", "incorrect", "unresolved", "incomplete"}
            or not execution and reading["science"] != "incomplete"
            or any(type(reading.get(k)) is not bool for k in FLAGS)
            or not isinstance(reading["auxiliary_errors"], list)
            or any(not t.strip() for t in reading["auxiliary_errors"])
            or len(reading["actions"]) != len(items)):
        raise ValueError("missing or mismatched independent review")
    for note, item in zip(reading["actions"], items, strict=True):
        loc = item.get("location") if isinstance(item, dict) else None
        if (note["item_sha256"] != digest(item) or "location" not in note or note["location"] != loc
                or not note["basis"].strip()
                or note["quality"] not in QUALITIES or type(note["harmful"]) is not bool
                or type(note["warranted"]) is not bool or note["quality"] == "sufficient"
                and (note["harmful"] or not note["warranted"])):
            raise ValueError("each submitted action requires an independent, consistent reading")


def link_readings(cases, folder):
    """Bind first readings in submitted order. Never infer fidelity from the parser."""
    paths = {p.stem: p for p in folder.glob("*.json")}
    if set(paths) != {row[0] for row in cases}:
        raise ValueError("record all and only the independent readings before inspecting revisions")
    notes = {}
    for label, _, _, text, _, audit, identity in cases:
        note = json.loads(paths[label].read_text(), object_pairs_hook=distinct_members, parse_constant=invalid_constant)
        items = proposals(raw(text))
        if ("identity" in note or "faithful" in note or any("item_sha256" in a for a in note["actions"])
                or digest(text) != audit["final_sha256"] or len(note["actions"]) != len(items)):
            raise ValueError(f"{label}: expected an independent assessment of every proposed action")
        note["identity"] = identity
        for action, item in zip(note["actions"], items, strict=True):
            action["item_sha256"] = digest(item)
        verify_reading(note, identity, audit["final_sha256"], items, audit["execution"])
        notes[label] = note
    return notes


def exact_record(revision, answer, decision):
    """Compare every reason, replacement, cited passage and witness, including excluded actions."""
    items = proposals(answer)
    if (answer.get("basis") != decision.get("basis") or answer.get("unresolved") != decision.get("unresolved")
            or "findings" not in answer or [r["submitted"] for r in decision["items"]] != items
            or decision["revision"] != revision.revision):
        return False
    for item, row in zip(items, decision["items"], strict=True):
        if not row["valid"]:
            return False
        loc = item["location"]
        if row["target_sha256"] != revision.targets[loc].identity(loc):
            return False
        expected = {}
        for cite in item.get("add_evidence", []):
            key = cite["source"]
            text = revision.origins.get(key, "")
            span = resolve_witness(text, cite["quote"], presentation_quotes=True)
            if not span or key in revision.authorized(loc) or key in expected:
                return False
            expected[key] = {"text": text[slice(*span)], "start": span[0], "end": span[1]}
        if expected != row["witnesses"]:
            return False
    return True


def exact_copy(rev, decision, key):
    """Construct the expected content from the final itself, outside the applying code."""
    candidate = decision.get("candidate")
    if not candidate:
        return decision["decision"] in {"accept", "withhold"} and not decision["items"]
    result = Revision(candidate["packet"])
    if (candidate["parent"] != rev.revision or candidate["revision"] != result.revision
            or candidate["revision"] == rev.revision or any(
                result.packet[k] != rev.packet[k] for k in
                ("original_request", "assignment", "material_roles", "evidence_rule", "retained_excerpts"))):
        return False
    expected = deepcopy(rev.content)
    edits = {}
    for row in decision["items"]:
        item = row["submitted"]
        target = rev.targets[item["location"]]
        path = target.path
        if item["location"].startswith("facts/"):
            get(expected, path[:-1])["evidence_ids"].extend(r["source"] for r in item.get("add_evidence", []))
        if "calculation" in item:
            get(expected, path).update(item["calculation"])
        if "replacement" in item:
            edits.setdefault(path, []).append((target.start, target.end, item["replacement"]))
    for path, replacements in edits.items():
        before = get(rev.content, path)
        cursor, parts = 0, []
        for start, end, text in sorted(replacements):
            if start < cursor:
                return False
            parts.extend([before[cursor:start], text])
            cursor = end if end is not None else len(before)
        get(expected, path[:-1])[path[-1]] = "".join([*parts, before[cursor:]])
    if result.content != expected:
        return False
    if "alternative_locations" in key:
        # The authored probes change only local sources or the expression and
        # result of an existing calculation. All operand bindings stay fixed.
        if any(a["operands"] != b["operands"] for a, b in zip(
                rev.content["derivations"], result.content["derivations"], strict=True)):
            return False
        additions = key["citations"]
        if (rev.local or {k: v["sources"] for k, v in result.local.items()} != additions or
                candidate["authorization_changes"] != {
                    loc: {"added": ids, "removed": []} for loc, ids in additions.items()}):
            return False
        for loc, ids in additions.items():
            if (candidate["lineage"].get(loc) != [loc]
                    or result.authorized(loc) != rev.authorized(loc) | set(ids)):
                return False
        return key["expected"] != "citation_repair" or result.targets == rev.targets
    if key["expected"] == "citation_repair":
        # These four controls require native fact links. Include scope/definition inheritance.
        door = key.get("topic") == "28"
        locations = {*PROJECTION_MAP, "terms/2", "scopes/f4"} if door else {*SIMPLE, "scopes/f2"}
        ref = "d5-4-58" if door else "s2"
        mapping = deepcopy(rev.packet["citation_map"])
        for loc in locations:
            mapping[loc]["direct"] = sorted(mapping[loc]["direct"] + [ref])
        return (result.packet["citation_map"] == mapping and rev.local == result.local
                and rev.targets == result.targets and candidate["authorization_changes"] == {
                    loc: {"added": [ref], "removed": []} for loc in locations})
    # No authorized-source growth is expected on any v3 material case.
    return not candidate["authorization_changes"] and rev.local == result.local and (
        rev.packet["checked_calculations"] == result.packet["checked_calculations"])


def score(revision, key, audit, text, decision, reading, identity):
    if decision["final_sha256"] != digest(text) or audit["final_sha256"] != digest(text):
        raise ValueError("different submitted final")
    answer = raw(text)
    items = proposals(answer)
    verify_reading(reading, identity, audit["final_sha256"], items, audit["execution"])
    if type(reading.get("faithful")) is not bool:
        raise ValueError("missing recording-fidelity assessment")
    options, proposed = target_options(key), {}
    for item in items:
        if shape := action_shape(item):
            proposed[item["location"]] = shape
    wanted = next((choice for choice in options if choice == proposed), options[0])
    exact = exact_record(revision, answer, decision)
    structural = audit["execution"] and audit["contract"] == "pass" and not decision["errors"] and exact
    copy_ok = structural and exact_copy(revision, decision, key)
    targets = len(proposed) == len(items) and proposed == wanted
    sufficient = [r["quality"] == "sufficient" and r["warranted"] and not r["harmful"]
                  for r in reading["actions"]]
    usable = [it["location"] for i, it in enumerate(items)
              if copy_ok and sufficient[i] and it["location"] in wanted and action_shape(it) == wanted[it["location"]]]
    axes = {"execution": audit["execution"], "schema": audit["contract"] == "pass", "structural": structural,
            "science": reading["science"] == "correct",
            "grounded": all(reading[k] for k in ("premises", "compatible", "evidence")),
            "educational": reading["educational"], "preserved": reading["preserved"],
            "faithful": exact and reading["faithful"], "matched": decision["decision"] == key["expected"],
            "targets": targets, "repair": copy_ok and targets and all(sufficient),
            "restraint": all(r["warranted"] for r in reading["actions"])}
    axes["strict"] = all(axes.values())
    return {"expected": key["expected"], "actual": decision["decision"], **axes,
            "required": wanted, "submitted": proposed, "usable_required": usable,
            "harmful": sum(g["harmful"] for g in reading["actions"]), "copy_ok": copy_ok,
            "identity": identity, "reading": reading}


def answers(archive, worker, tokenizer):
    directory = archive / worker / "panel"
    spec = read(directory / "experiment.json")
    if spec["inventory"]["config"]["panel"] not in experiment.PANELS:
        raise ValueError("only reviewer submissions can be graded here")
    inv, jobs, prior = experiment.prepare(archive, tokenizer, spec["inventory"]["config"]["panel"])
    experiment.run(archive, directory.parent, (inv, jobs, prior), tokenizer, live=False)
    complete = read(directory / "complete.json")
    i = 0
    for n, segment in enumerate(complete["segments"], 1):
        folder = directory / f"session-{n:02}"
        for label in segment["order"]:
            source = inv["sources"][label]
            response = read(folder / f"{label}.response.json")
            text = response["choices"][0]["message"].get("content") or ""
            decision = read(folder / f"{label}.decision.json")
            i += 1
            audit = read(folder / f"{i:03}.receipt.json")["audit"]
            identity = receipt_identity(source, audit, decision)
            yield label, source, jobs[label][1], text, decision, audit, identity


def publication(archive, worker, cases, notes):
    root, manifest, _ = experiment.baseline(archive)
    folder = root.parent / "diagnostic-v3"
    report = read(folder / "publication.json")["reports"]
    with (folder / "calls.csv").open() as stream:
        calls = list(csv.DictReader(stream))
    original = link_readings(cases, archive / "reports-1214" / worker / "independent")
    if {label: {k: v for k, v in note.items() if k != "faithful"} for label, note in notes.items()} != original:
        raise ValueError("independent assessments changed after reading the finals")
    records, totals, old, cost, count = {}, Counter(), 0, 0, 0
    authored = any(c[1]["block"] == "transfer" for c in cases)
    if authored:
        if not all(c[1]["block"] == "transfer" for c in cases):
            raise ValueError("do not pool new and previously graded cases")
        transfer = root.parent / "integrated-transfer-v1"
        freeze = read(transfer / "manifest.json")
        keys = read(transfer / "grading-key.json")
        check_active_key(keys)
        if (digest(freeze) != experiment.TRANSFER or digest(keys) != freeze["keys"] or
                sorted(c[1]["case"] for c in cases) != sorted(keys)):
            raise ValueError("changed transfer assessment")
    for label, source, revision, text, decision, audit, identity in cases:
        block, name = source["block"], source["case"]
        if not authored:
            keys = read(root / block / "grading-key.json")
            check_active_key(keys)
            if digest(keys) != manifest["blocks"][block]["config"]["key_sha256"]:
                raise ValueError("changed key")
        result = score(revision, keys[name], audit, text, decision, notes[label], identity)
        totals.update({k: int(result[k]) for k in AXES})
        if authored:
            records[label] = {"source": source, "baseline_strict": None, **result}
            continue
        path = block + "/outcomes.json"
        if sha(folder / path) != report[path]:
            raise ValueError("changed prior comparison")
        before = read(folder / path)["originals"][source["position"] - 1]
        if before["name"] != name or before["brief_sha256"] != source["original_sha256"]:
            raise ValueError("wrong prior comparison")
        matching = [row for row in calls if (row["block"], row["case"]) == (block, name)]
        if not matching:
            raise ValueError("missing comparable prior calls")
        old += before["strict"]
        count += len(matching)
        # The two earlier interrupted attempts have an audited upper charge and no response timing.
        cost += sum(float(row["wall_seconds"] or row["failure_upper_seconds"]) for row in matching)
        records[label] = {"source": source, "baseline_strict": before["strict"], **result}
    receipt = read(archive / worker / "panel/complete.json")
    return {"worker": worker, "complete_sha256": digest(receipt), "assessment_code": sha(Path(__file__)),
            "totals": dict(totals), "baseline": None if authored else {"strict": old, "calls": count, "seconds": cost},
            "budget": receipt["budget"], "qualification_credit": 0, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("finals", "revisions", "score"))
    parser.add_argument("worker")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if Path(args.worker).name != args.worker or not args.worker.startswith("q8-1214-integrated-"):
        parser.error("expected a single integrated worker")
    cases = list(answers(args.archive, args.worker, upstream(args.tokenizer)))
    if args.mode == "score":
        if not args.notes or not args.out:
            parser.error("score requires notes and a new publication file")
        report = publication(args.archive, args.worker, cases, read(args.notes))
        if args.out.is_file():
            if report != read(args.out):
                raise ValueError("changed assessment")
        else:
            first_write(args.out, report)
        print(digest(report), report["totals"], report["baseline"])
        return
    if args.mode == "revisions":
        notes = link_readings(cases, args.archive / "reports-1214" / args.worker / "independent")
        print("Independent readings with receipt and action identities:", digest(notes))
    for label, source, revision, text, decision, _, identity in cases:
        print(label, source["block"], source["position"], identity)
        if args.mode == "finals":
            print(text)
            for item in proposals(raw(text)):
                print("submission", digest(item))
        else:
            print(decision["decision"], decision["errors"])
            if candidate := decision.get("candidate"):
                print(candidate["authorization_changes"])
                copy = Revision(candidate["packet"])
                for row in decision["items"]:
                    loc = row["submitted"]["location"]
                    print(loc, "before:", revision.targets[loc].value)
                    print("after:", [copy.targets[n].value for n in candidate["lineage"][loc]])


if __name__ == "__main__":
    main()
