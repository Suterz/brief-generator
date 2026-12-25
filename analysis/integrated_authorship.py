"""Read one unidentified first draft at a time. Join arms only after all readings are complete."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import io
import json
from pathlib import Path

from briefgen.contracts import HASH, TEXT, choices, digest, obj, read, seq, validate
from briefgen.runtime import sha
from scripts import research_integrated_author as author
from scripts import research_q8_integrated as experiment
from scripts.research_q8_audit import upstream
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_json_repair import distinct_members, invalid_constant


AXES = ("science", "support", "teaching")
ISSUE = obj(location=TEXT, axes=seq(choices(*AXES), 1, len(AXES)), reason=TEXT,
            evidence=seq(obj(source=TEXT, quote=TEXT)))
READING = obj(view_sha256=HASH, basis=TEXT, issues={"type": "array", "items": ISSUE},
              **{k: choices("pass", "fail", "incomplete") for k in AXES})
COST = ("wall_seconds", "prompt_tokens", "generated_tokens", "reasoning_tokens")


def view(packet, response):
    """Allowlist the learner context and authorized source fields, regardless of the arm."""
    return {"id": digest(response["id"]), "request": packet["request"], "requirements": packet["requirements"],
            "sources": [{k: r[k] for k in ("id", "publisher", "url")} for r in packet["sources"]],
            "passages": [{k: r[k] for k in ("id", "quote", "source_id", "start", "end", "requirements")}
                         for r in packet["passages"]],
            "submission": response["choices"][0]["message"].get("content") or ""}


def reading_order(views):
    """Separate counterpart readings by a full round and mask original presentation order."""
    groups = defaultdict(list)
    for pin, item in views.items():
        groups[digest(item["request"])].append(pin)
    ordered = sorted(groups.values(), key=lambda pins: (-len(pins), min(pins)))
    return [sorted(group)[i] for i in range(max(map(len, ordered))) for group in ordered if i < len(group)]


def check_reading(item, note):
    validate(READING, note)
    if note["view_sha256"] != digest(item):
        raise ValueError("reading is for a different submission or evidence packet")
    axes = {axis for issue in note["issues"] for axis in issue["axes"]}
    if axes != {axis for axis in AXES if note[axis] != "pass"}:
        raise ValueError("record the affected fields for every failed or incomplete assessment")
    evidence = {row["id"]: row["quote"] for row in item["passages"]}
    evidence.update({r["id"]: r["text"] for r in item["request"]["material"]
                     if r["status"] in {"approved", "hypothetical"}})
    for issue in note["issues"]:
        for witness in issue["evidence"]:
            if witness["quote"] not in evidence.get(witness["source"], ""):
                raise ValueError("a witness must occur in a retained excerpt or authorized material")
    return {k: note[k] == "pass" for k in AXES}


def submissions(archive, worker, tokenizer):
    """Offline replay authenticates all first attempts without displaying validation results."""
    folder = archive / worker / "panel"
    prepared = experiment.prepare(archive, tokenizer, "authoring")
    inventory, jobs, _ = prepared
    if inventory["config"]["protocol"] != author.PROTOCOL:
        raise ValueError("expected a first-draft experiment")
    with redirect_stdout(io.StringIO()):
        experiment.run(archive, folder.parent, prepared, tokenizer, live=False)
    complete = read(folder / "complete.json")
    views, records = {}, {}
    for n, segment in enumerate(complete["segments"], 1):
        session = folder / f"session-{n:02}"
        for label in segment["order"]:
            request, (_, _, packet) = jobs[label]
            response = read(session / f"{label}.response.json")
            item = view(packet, response)
            pin = digest(item)
            if pin in views:
                raise ValueError("duplicate draft identity")
            views[pin] = item
            records[pin] = {"label": label, "source": inventory["sources"][label],
                            "request_sha256": digest(request), "session": session}
    if len(views) != 17:
        raise ValueError("expected 17 distinct draft receipts")
    return views, records, complete


def next_view(views, notes):
    order = reading_order(views)
    if set(notes) != set(order[:len(notes)]):
        raise ValueError("changed reading order or unrelated assessment")
    for pin in order:
        if pin not in notes:
            return pin, views[pin]
        check_reading(views[pin], notes[pin])
    return None


def grade(item, note, event, decision):
    scientific = check_reading(item, note)
    final = item["submission"]
    audit = event["audit"]
    if (digest(final) != decision["final_sha256"] or digest(final) != audit["final_sha256"]
            or digest(audit["raw_id"]) != item["id"] or decision["execution"] != audit["execution"]
            or digest(decision) != event["decision_sha256"] or decision["release"]):
        raise ValueError("changed draft or mechanical result")
    axes = {"execution": audit["execution"], "schema": audit["contract"] == "pass",
            "recovered": decision["recovered"], **scientific}
    return {**axes, "strict": all(axes.values()), "reading": note, "characters": len(final),
            "response_sha256": audit["response_sha256"], "final_sha256": audit["final_sha256"],
            "error": decision.get("error"), "bundle_sha256": decision.get("bundle_sha256"),
            **{k: event[k] for k in COST}}


def compare(records, comparisons):
    """Report transitions and costs; a passing pair alone does not show a treatment effect."""
    pairs = {}
    for name, comparison in comparisons.items():
        a, b = (records[comparison[k]] for k in ("control", "treatment"))
        study, topic = name.split("/")
        if (a["source"]["topic"] != topic or b["source"]["topic"] != topic
                or a["source"]["arm"] != "control" or (a is b) != comparison["same"]
                or not comparison["same"] and b["source"]["arm"] != study):
            raise ValueError("unexpected comparison or duplicated control")
        pairs[name] = {**comparison, "changed": {
            key: [a[key], b[key]] for key in (*AXES, "execution", "schema", "recovered", "strict")
            if a[key] != b[key]}, "delta": {k: b[k] - a[k] for k in (*COST, "characters")}}
    return pairs


def publication(archive, worker, views, records, notes, complete):
    if next_view(views, notes) is not None:
        raise ValueError("finish all independent readings before examining the arms")
    results, totals = {}, Counter()
    for i, (pin, info) in enumerate(records.items(), 1):
        session, label = info["session"], info["label"]
        event = read(session / f"{i:03}.receipt.json")
        decision = read(session / f"{label}.decision.json")
        if event["attempt"]["label"] != label or event["attempt"]["request_sha256"] != info["request_sha256"]:
            raise ValueError("wrong draft receipt")
        result = grade(views[pin], notes[pin], event, decision)
        results[info["request_sha256"]] = {"source": info["source"], "label": label, **result}
        totals.update({k: int(result[k]) for k in (*AXES, "execution", "schema", "recovered", "strict")})
    preflight = read(archive / "reports-1214/integrated-authoring-v1/preflight.json")
    if (digest(preflight) != author.PREFLIGHT or set(results) != set(preflight["renders"])
            or any(sum(r[k] for r in results.values()) != complete["budget"][k] for k in COST[1:])
            or sum(r["wall_seconds"] for r in results.values()) != complete["budget"]["model_seconds"]):
        raise ValueError("request inventory or cost differs from the experiment")
    return {"worker": worker, "complete_sha256": digest(complete), "assessment_code": sha(Path(__file__)),
            "results": results, "pairs": compare(results, preflight["comparisons"]), "totals": dict(totals),
            "budget": complete["budget"], "qualification_credit": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("next", "record", "score"))
    parser.add_argument("worker")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--note", type=Path)
    args = parser.parse_args()
    if (Path(args.worker).name != args.worker or not args.worker.startswith("q8-1214-integrated-authoring-")
            or (args.mode == "record") != bool(args.note)):
        parser.error("use one authoring worker and supply --note only with record")
    views, records, complete = submissions(args.archive, args.worker, upstream(args.tokenizer))
    out = args.archive / "reports-1214" / args.worker
    folder = out / "independent"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    notes = {p.stem: read(p) for p in folder.glob("*.json")}
    if args.mode == "score":
        result = publication(args.archive, args.worker, views, records, notes, complete)
        path = out / "authorship.json"
        if not path.exists():
            first_write(path, result)
        if read(path) != result:
            raise ValueError("authorship report changed")
        print(digest(result), result["totals"])
        return
    pending = next_view(views, notes)
    if pending is None:
        if args.note:
            parser.error("all drafts already have readings")
        print("All independent readings are complete.")
        return
    pin, item = pending
    if args.note:
        note = json.loads(args.note.read_text(), object_pairs_hook=distinct_members, parse_constant=invalid_constant)
        check_reading(item, note)
        first_write(folder / f"{pin}.json", note)
        print("Recorded", pin, digest(note))
    else:
        print(json.dumps({"view_sha256": pin, **item}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
