#!/usr/bin/env python3
"""Summarize scoped reviewer receipts by stage, verdict and cost."""
import argparse
import collections
import json
import statistics
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def stage_counts(record):
    counts = collections.Counter()
    facts = record.get("facts") or {}
    for value in facts.values():
        if isinstance(value, dict):
            counts["fact:" + value.get("status", "missing")] += 1
    for group in record.get("prose") or []:
        for value in (group.get("result") or {}).values():
            if isinstance(value, dict):
                counts["prose:" + value.get("status", "missing")] += 1
    for challenge in record.get("challenges") or []:
        counts["challenge:" + challenge.get("status", "missing")] += 1
    return dict(sorted(counts.items()))


def cost(directory, label):
    calls, seconds, prompt, completion = 0, [], 0, 0
    for path in directory.glob("*.json"):
        if ".input." in path.name or ".response." in path.name:
            continue
        if label not in path.name:
            continue
        try:
            value = load(path)
        except (ValueError, OSError):
            continue
        if not isinstance(value, dict) or "wall_seconds" not in value:
            continue
        calls += 1
        seconds.append(value["wall_seconds"])
        raw = path.with_suffix(".response.json")
        if raw.exists():
            usage = load(raw).get("usage") or {}
            prompt += usage.get("prompt_tokens") or 0
            completion += usage.get("completion_tokens") or 0
    return {"calls": calls, "wall_seconds": round(sum(seconds), 2),
            "median_call_seconds": round(statistics.median(seconds), 2) if seconds else None,
            "prompt_tokens": prompt, "completion_tokens": completion}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    cases = load(args.cases)
    expected = {f"{topic}-{kind}": ("reject" if kind == "flawed" else "accept")
                for kind in ("flawed", "accepted") for topic in cases[kind]}
    rows = {}
    for path in sorted(args.out.glob("review-v8-*.json")):
        label = path.stem.replace("review-v8-", "")
        record = load(path)
        decision = record.get("decision", "missing")
        rows[label] = {
            "expected": expected.get(label),
            "decision": decision,
            "match": decision == expected.get(label),
            "stages": stage_counts(record),
            "findings": [{"location": item.get("location"), "kind": item.get("kind"),
                          "observation": item.get("observation", "")[:240]}
                         for item in record.get("findings") or []],
            "errors": record.get("errors") or [],
            "uncertain": record.get("uncertain") or [],
            **cost(args.out, label),
        }
    summary = {
        "cases": len(rows),
        "matches": sum(row["match"] for row in rows.values()),
        "false_accepts": sum(row["expected"] == "reject" and row["decision"] == "accept"
                             for row in rows.values()),
        "false_rejects": sum(row["expected"] == "accept" and row["decision"] == "reject"
                             for row in rows.values()),
        "withheld": sum(row["decision"] == "withhold" for row in rows.values()),
        "reviewer_errors": sum(row["decision"] == "reviewer_error" for row in rows.values()),
        "model_calls": sum(row["calls"] for row in rows.values()),
        "total_wall_seconds": round(sum(row["wall_seconds"] for row in rows.values()), 2),
    }
    result = {"summary": summary, "cases": rows}
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if args.json:
        args.json.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
