"""Aggregate independent judgments on complete free-form reviewer outputs."""
import argparse
from collections import Counter
from pathlib import Path

from briefgen.contracts import read, save
from briefgen.runtime import sha
from scripts.research_benchmark_scope import check_active_key, check_active_packet


DISPOSITIONS = {"accept", "material_correction", "citation_repair", "withhold"}


def ratio(count, total):
    return count / total if total else None


def score(run, key, grades):
    check_active_key(key)
    if (run / "packets.json").exists():
        check_active_packet(read(run / "packets.json"))
    metrics = read(run / "metrics.json")
    if set(metrics) != set(key) or set(grades) != {label for label, row in metrics.items() if row["scorable"]}:
        raise ValueError("require exactly one independent grade for every scorable response in the frozen case set")
    matrix, cases = {}, {}
    true_findings = false_findings = 0
    for label, expected in key.items():
        verdict = expected["expected"]
        if metrics[label]["scorable"]:
            grade = grades[label]
            if (grade["response_sha256"] != sha(run / f"{label}.response.json")
                    or grade["disposition"] not in DISPOSITIONS or not grade.get("basis")
                    or type(grade["decisive"]) is not bool):
                raise ValueError(f"{label}: grade is not bound to its raw response or lacks an independent basis")
            for key_name in ("true_material_findings", "false_material_findings"):
                if type(grade[key_name]) is not int or grade[key_name] < 0:
                    raise ValueError(f"{label}: invalid finding counts")
            true_findings += grade["true_material_findings"]
            false_findings += grade["false_material_findings"]
        else:
            grade = {"disposition": "error", "decisive": False, "basis": metrics[label]["status"]}
        actual = grade["disposition"]
        matrix.setdefault(verdict, Counter())[actual] += 1
        cases[label] = {"expected": verdict, **grade, "match": verdict == actual and grade["decisive"]}
    valid = [row for row in cases.values() if row["expected"] == "accept"]
    material = [row for row in cases.values() if row["expected"] == "material_correction"]
    material_detected = sum(row["match"] for row in material)
    matched = sum(row["match"] for row in cases.values())
    measured_seconds = sum(row.get("wall_seconds", 0) for row in metrics.values())
    return {
        "cases": cases, "matrix": matrix,
        "metrics": {"cases": len(cases), "correct": matched, "accuracy": ratio(matched, len(cases)),
                    "material_detected": material_detected, "material_cases": len(material),
                    "material_precision": ratio(true_findings, true_findings + false_findings),
                    "material_recall": ratio(material_detected, len(material)),
                    "material_false_negative_rate": ratio(len(material) - material_detected, len(material)),
                    "material_false_positive_rate": ratio(sum(row["disposition"] == "material_correction"
                                                               for row in valid), len(valid)),
                    "unsafe_material_acceptances": sum(row["disposition"] == "accept" for row in material),
                    "correctly_accepted": sum(row["match"] for row in valid), "valid_cases": len(valid),
                    "unnecessary_interventions": sum(not row["match"] for row in valid),
                    "citation_repairs_correct": sum(row["match"] and row["expected"] == "citation_repair"
                                                    for row in cases.values()),
                    "runtime_errors": sum(row["disposition"] == "error" for row in cases.values()),
                    "total_call_seconds": measured_seconds,
                    "call_seconds_per_correct_disposition": ratio(measured_seconds, matched)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "key", "grades", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    save(args.out, score(args.run, read(args.key), read(args.grades)))


if __name__ == "__main__":
    main()
