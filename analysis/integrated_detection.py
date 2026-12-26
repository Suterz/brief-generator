"""Score the frozen detection-only science screen after independent readings."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from analysis import integrated_assessment as assessment
from briefgen.contracts import digest, read
from scripts import research_q8_integrated as experiment
from scripts.research_q8_diagnostic_ledger import first_write


REFERENCE = "q8-1214-integrated-science-packet-lesson-24e947d"
REFERENCE_GRADES = "f8419cfb71af7a812076b0db1711121db7a9ad0ece5140897e0e989daf2b6d0d"


def publication(archive, worker, cases, readings):
    panel = archive / worker / "panel"
    configuration = read(panel / "experiment.json")["inventory"]["config"]
    mode = configuration["panel"]
    if mode not in {"science-packet-detect", "science-packet-challenge"} or not configuration["detection_only"]:
        raise ValueError("expected a frozen objection screen")
    originals = experiment.PANELS[mode][2]
    if [(source["block"], source["position"]) for _, source, *_ in cases] != originals:
        raise ValueError("different scientific originals or order")
    complete = read(panel / "complete.json")
    prior = read(archive / "reports-1214" / REFERENCE / "scores.json")
    if digest(prior) != REFERENCE_GRADES:
        raise ValueError("different lesson-first grading obligations")
    prior_rows = {digest(row["source"]): row for row in prior["records"].values()}
    required = {label: set(prior_rows[digest(source)]["required"]) for label, source, *_ in cases}
    records, totals = {}, Counter()
    for label, source, inputs, text, decision, audit, identity in cases:
        revision = inputs[0] if configuration.get("challenge") else inputs
        reading = readings[label]
        targets = required[label]
        if "candidate" in decision or reading["identity"] != identity:
            raise ValueError("unexpected candidate, input or reading")
        exact = assessment.exact_record(revision, assessment.raw(text), decision)
        expected = "objections" if targets else "no_objections"
        sufficient = [a["location"] for a in reading["actions"]
                      if a["quality"] == "sufficient" and a["warranted"] and not a["harmful"]]
        axes = {
            "execution": audit["execution"],
            "faithful": exact,
            "structure": audit["contract"] == "pass" and not decision["errors"],
            "science": reading["science"] == "correct",
            "grounded": all(reading[k] for k in ("premises", "compatible", "evidence")),
            "correct_disposition": decision["decision"] == expected,
            "exact_objections": set(sufficient) == targets and len(reading["actions"]) == len(targets),
        }
        strict = all(axes.values())
        counts = {"strict_detection": int(strict), "necessary_detected": len(set(sufficient) & targets),
                  "unnecessary": sum(not a["warranted"] for a in reading["actions"]),
                  "questions": len(decision.get("unresolved", [])), "controls_preserved": int(strict and not targets)}
        totals.update({**axes, **counts})
        records[label] = {"source": source, "required": sorted(targets), "decision": decision["decision"],
                          "identity": identity, "axes": axes, "counts": counts, "reading": reading}
    result = {"worker": worker, "complete_sha256": digest(complete), "budget": complete["budget"],
            "reference_grades": REFERENCE_GRADES, "required": sum(map(len, required.values())),
            "controls": sum(not targets for targets in required.values()),
            "totals": dict(totals), "records": records, "qualification_credit": 0}
    if mode == "science-packet-challenge":
        result["mode"] = "conditional_objection_check"
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("decisions", "score"))
    parser.add_argument("worker")
    for name in ("archive", "tokenizer"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    worker = args.worker
    if Path(worker).name != worker or not worker.startswith(
            ("q8-1214-integrated-science-packet-detect-", "q8-1214-integrated-science-packet-challenge-")):
        parser.error("expected a single objection-screen worker")
    folder = args.archive / "reports-1214" / worker
    cases = list(assessment.answers(args.archive, worker, assessment.upstream(args.tokenizer)))
    readings = assessment.link_readings(cases, folder / "independent")
    result = publication(args.archive, worker, cases, readings)
    if args.mode == "decisions":
        for label, row in result["records"].items():
            print(label, row["decision"], row["axes"], row["counts"])
        return
    path = folder / "detection-scores.json"
    if not path.exists():
        first_write(path, result)
    if read(path) != result:
        raise ValueError("earlier detection assessment differs")
    print(digest(result), result["totals"], result["budget"])


if __name__ == "__main__":
    main()
