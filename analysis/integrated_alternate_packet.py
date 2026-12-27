"""Read and grade the alternate stack against the frozen lesson-first science obligations."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from analysis import integrated_assessment as grading
from analysis.integrated_detection import REFERENCE_GRADES
from briefgen.contracts import digest, read
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import decide
from briefgen.runtime import sha
from scripts import research_q8_alternate_packet as alternate
from scripts.research_q8_diagnostic_ledger import first_write


def captures(archive, worker):
    root = archive / worker
    panel = root / "panel"
    plan, jobs = alternate.prepare(archive, read(panel / "experiment.json").get("reasoning_limit"))
    result = alternate.audit(panel, plan, jobs)
    if (read(panel / "complete.json") != result or (root / "exit-code").read_text().strip() != "0"
            or read(root / "ended.json")["code"] != 0):
        raise ValueError("different or incomplete alternate capture")
    for label, (_, _, revision) in jobs.items():
        row = result["records"][label]
        path = panel / f"{label}.response.json"
        final = (read(path)["choices"][0]["message"].get("content") or "") if path.is_file() else ""
        source = plan["requests"][label]["source"]
        yield label, source, revision, final, row, sha(panel / f"{label}.json")


def cases(captured):
    for label, source, revision, final, row, receipt in captured:
        saved = decide(revision, final, execution=row["execution"], packet_evidence=True)
        audit = {**row, "final_sha256": digest(final), "contract": row.get("contract", "fail")}
        identity = digest({"source": source, "record": row, "capture_sha256": receipt, "decision": digest(saved)})
        yield label, source, revision, final, saved, audit, identity


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("finals", "revisions", "score"))
    parser.add_argument("worker")
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    if Path(args.worker).name != args.worker or not args.worker.startswith("q8-1214-alternate-packet-"):
        parser.error("expected a single alternate packet worker")
    raw = list(captures(args.archive, args.worker))
    if args.mode == "finals":
        for label, _, _, final, row, _ in raw:
            print(label, row["execution"], digest(final), row["seconds"], "\n" + final)
        return
    assessed = list(cases(raw))
    folder = args.archive / "reports-1214" / args.worker
    notes = grading.link_readings(assessed, folder / "independent")
    prior = read(folder.parent / alternate.PANEL / "scores.json")
    if digest(prior) != REFERENCE_GRADES:
        raise ValueError("the lesson-first reference grades changed")
    results, totals = {}, Counter()
    for label, source, revision, final, decision, audit, identity in assessed:
        old = prior["records"][label]
        if source != old["source"] or not all(row["material"] and not row["sources"] for row in old["required"].values()):
            raise ValueError("different paired scientific obligations")
        key = {"expected": old["expected"], "material": sorted(old["required"]), "citations": {},
               "alternative_locations": []}
        note = notes[label]
        note["faithful"] = grading.exact_record(revision, grading.raw(final), decision)
        grade = grading.score(revision, key, audit, final, decision, note, identity)
        totals.update({name: int(grade[name]) for name in grading.AXES})
        results[label] = {**grade, "source": source, "seconds": audit["seconds"], "reference_strict": old["strict"]}
        if args.mode == "revisions":
            print(label, decision["decision"], decision["errors"])
            if candidate := decision.get("candidate"):
                changed = Revision(candidate["packet"])
                for row in decision["items"]:
                    loc = row["submitted"]["location"]
                    print(loc, "before:", revision.targets[loc].value)
                    print("after:", [changed.targets[v].value for v in candidate["lineage"][loc]])
    record = {"reference_grades": REFERENCE_GRADES, "worker": args.worker, "records": results,
              "totals": dict(totals), "qualification_credit": 0}
    if args.mode == "score":
        dest = folder / "scores.json"
        if not dest.exists():
            first_write(dest, record)
        if read(dest) != record:
            raise ValueError("the alternate assessment changed")
    print(digest(record), dict(totals))


if __name__ == "__main__":
    main()
