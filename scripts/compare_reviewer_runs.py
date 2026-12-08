#!/usr/bin/env python3
"""Compare two reviewer runs on the same frozen cases, including cost."""
import argparse
import json
import statistics
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def case_labels(cases, only):
    selected = set(only)
    rows = {}
    for kind, expected in (("flawed", "reject"), ("accepted", "accept")):
        for topic in cases[kind]:
            if selected and topic not in selected:
                continue
            rows[f"{topic}-{kind}"] = expected
    return rows


def receipt_calls(directory, label):
    calls, seconds, prompt_tokens, completion_tokens = 0, [], 0, 0
    for path in directory.glob("*.json"):
        if ".input." in path.name or ".response." in path.name:
            continue
        try:
            value = load(path)
        except (ValueError, OSError):
            continue
        if not isinstance(value, dict) or "wall_seconds" not in value:
            continue
        if label not in path.name:
            continue
        calls += 1
        seconds.append(value["wall_seconds"])
        raw = path.with_suffix(".response.json")
        if raw.exists():
            usage = load(raw).get("usage") or {}
            prompt_tokens += usage.get("prompt_tokens") or 0
            completion_tokens += usage.get("completion_tokens") or 0
    return {"calls": calls, "wall_seconds": round(sum(seconds), 3),
            "median_call_seconds": round(statistics.median(seconds), 3) if seconds else None,
            "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}


def run_summary(directory, labels):
    gate = load(directory / "gate.json") if (directory / "gate.json").exists() else {}
    rows = {}
    for label, expected in labels.items():
        record_path = directory / f"review-v8-{label}.json"
        record = load(record_path) if record_path.exists() else {}
        decision = record.get("decision", "missing")
        gate_case = gate.get("cases", {}).get(label, {})
        cost = receipt_calls(directory, label)
        rows[label] = {
            "expected": expected,
            "decision": decision,
            "match": decision == expected,
            "false_accept": expected == "reject" and decision == "accept",
            "false_reject": expected == "accept" and decision == "reject",
            "reviewer_error": decision == "reviewer_error",
            "defect_named": gate_case.get("defect_named"),
            "findings": len(record.get("findings", [])),
            "errors": len(record.get("errors", [])),
            **cost,
        }
    total = len(rows)
    seconds = [row["wall_seconds"] for row in rows.values()]
    return {
        "cases": rows,
        "summary": {
            "cases": total,
            "matches": sum(row["match"] for row in rows.values()),
            "false_accepts": sum(row["false_accept"] for row in rows.values()),
            "false_rejects": sum(row["false_reject"] for row in rows.values()),
            "reviewer_errors": sum(row["reviewer_error"] for row in rows.values()),
            "defects_named": sum(row["defect_named"] is True for row in rows.values()),
            "model_calls": sum(row["calls"] for row in rows.values()),
            "total_wall_seconds": round(sum(seconds), 3),
            "median_case_seconds": round(statistics.median(seconds), 3) if seconds else None,
            "prompt_tokens": sum(row["prompt_tokens"] for row in rows.values()),
            "completion_tokens": sum(row["completion_tokens"] for row in rows.values()),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--only", default="")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    cases = load(args.cases)
    only = {item for item in args.only.split(",") if item}
    labels = case_labels(cases, only)
    result = {
        "baseline": str(args.baseline),
        "candidate": str(args.candidate),
        "baseline_summary": run_summary(args.baseline, labels),
        "candidate_summary": run_summary(args.candidate, labels),
    }
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
