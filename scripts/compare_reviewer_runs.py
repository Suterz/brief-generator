#!/usr/bin/env python3
"""Compare two reviewer runs on the same frozen cases, including cost."""
import argparse
import json
import statistics
import sys
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from briefgen.educational_quality import active_ref, check_manifest


def load(path):
    return json.loads(path.read_text())


def case_labels(cases, only):
    check_manifest(cases)
    selected = set(only)
    rows = {}
    for kind, expected in (("flawed", "reject"), ("accepted", "accept")):
        for topic in cases[kind]:
            if selected and topic not in selected:
                continue
            rows[f"{topic}-{kind}"] = expected
    return rows


def receipt_calls(directory, label=None):
    seconds, responses, invalid, prompt_tokens, completion_tokens = [], 0, 0, 0, 0
    attempts = list(directory.glob(f"*-{label}-*.input.json" if label else "*.input.json"))
    for path in attempts:
        stem = path.name.removesuffix(".input.json")
        receipt = directory / f"{stem}.json"
        raw = directory / f"{stem}.response.json"
        if receipt.exists():
            seconds.append(load(receipt)["wall_seconds"])
        if not raw.exists():
            continue
        responses += 1
        invalid += not receipt.exists()
        usage = load(raw).get("usage") or {}
        prompt_tokens += usage.get("prompt_tokens") or 0
        completion_tokens += usage.get("completion_tokens") or 0
    return {"calls": len(attempts), "raw_responses": responses, "unvalidated_responses": invalid,
            "timed_calls": len(seconds), "wall_seconds": round(sum(seconds), 3),
            "median_call_seconds": round(statistics.median(seconds), 3) if seconds else None,
            "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}


def run_summary(directory, labels):
    gate = load(directory / "gate.json") if (directory / "gate.json").exists() else {}
    rows = {}
    for label, expected in labels.items():
        record_path = directory / f"review-v8-{label}.json"
        record = load(record_path) if record_path.exists() else {}
        if not active_ref({"topic": label.partition("-")[0]}) or not active_ref(record):
            raise ValueError("retired historical benchmark cannot enter a comparison")
        decision = record.get("decision", "missing")
        gate_case = gate.get("cases", {}).get(label, {})
        cost = receipt_calls(directory, label)
        rows[label] = {
            "expected": expected,
            "decision": decision,
            "bundle_sha256": record.get("bundle_sha256"),
            "match": decision == expected,
            "false_accept": expected == "reject" and decision == "accept",
            "false_reject": expected == "accept" and decision == "reject",
            "reviewer_error": decision == "reviewer_error",
            "withheld": decision == "withhold",
            "defect_named": gate_case.get("defect_named"),
            "findings": len(record.get("findings", [])),
            "errors": len(record.get("errors", [])),
            "response_contract_errors": sum(error["kind"] in {"response_contract", "reviewer_contract"}
                                            for error in record.get("errors", [])),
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
            "withheld": sum(row["withheld"] for row in rows.values()),
            "missing": sum(row["decision"] == "missing" for row in rows.values()),
            "defects_named": sum(row["defect_named"] is True for row in rows.values()),
            "model_calls": sum(row["calls"] for row in rows.values()),
            "raw_responses": sum(row["raw_responses"] for row in rows.values()),
            "unvalidated_responses": sum(row["unvalidated_responses"] for row in rows.values()),
            "response_contract_errors": sum(row["response_contract_errors"] for row in rows.values()),
            "timed_calls": sum(row["timed_calls"] for row in rows.values()),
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
    configs = [load(path / "config.json") if (path / "config.json").exists() else {}
               for path in (args.baseline, args.candidate)]
    if all(configs) and any(configs[0].get(key) != configs[1].get(key)
                            for key in ("model", "cases_sha256", "budget")):
        parser.error("runs must use the same model runtime, manifest and budget")
    result = {
        "baseline": str(args.baseline),
        "candidate": str(args.candidate),
        "configs": configs,
        "baseline_summary": run_summary(args.baseline, labels),
        "candidate_summary": run_summary(args.candidate, labels),
    }
    for label in labels:
        left = result["baseline_summary"]["cases"][label]["bundle_sha256"]
        right = result["candidate_summary"]["cases"][label]["bundle_sha256"]
        if left and right and left != right:
            parser.error(f"{label}: runs used different frozen bundles")
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
