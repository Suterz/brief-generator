"""Summarize operational measures and prepare a blinded semantic review."""
from argparse import ArgumentParser
from collections import Counter
import csv
from datetime import datetime
from pathlib import Path
from random import Random
from statistics import median

from briefgen.contracts import read, save


SEMANTIC_DIMENSIONS = (
    "understood_claim", "governing_relationship", "retained_conditions",
    "checked_entailment", "correct_verdict", "named_decisive_defect",
)


def gpu_samples(path):
    with path.open() as stream:
        for row in csv.reader(stream):
            try:
                stamp = datetime.strptime(row[0].strip(), "%Y/%m/%d %H:%M:%S.%f")
                yield stamp.timestamp(), int(row[2])
            except (ValueError, IndexError):
                continue


def collect(out):
    rows = []
    for arm, profile in (("A", "off"), ("B", "off"), ("C", "on"), ("D", "on")):
        folder = out / profile
        if not (folder / "gpu-memory.csv").exists():
            continue
        memory = list(gpu_samples(folder / "gpu-memory.csv"))
        for file in sorted(folder.glob(f"{arm}-*.json")):
            if file.name.endswith((".response.json", ".input.json")):
                continue
            receipt = read(file)
            raw_file = file.with_suffix(".response.json")
            raw = read(raw_file)["choices"][0]["message"] if raw_file.exists() else {}
            request = read(file.with_suffix(".input.json"))["request"]
            extraction = out / "extract" / file.name
            observed = [mib for time, mib in memory
                        if receipt["started_epoch"] <= time <= receipt.get("finished_epoch", 0)]
            rows.append({"arm": arm, "call": file.stem, "status": receipt["status"],
                         "contract": receipt.get("response_contract"), "memory_mib": max(observed, default=None),
                         "wall_seconds": receipt["wall_seconds"], "usage": receipt.get("usage"),
                         "reasoning_tokens": receipt.get("reasoning_tokens"),
                         "prompt": request["messages"], "answer": raw.get("content"),
                         "extraction": read(extraction).get("parsed") if extraction.exists() else None})
    return rows


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--grades", type=Path, help="Independent assessment keyed by blinded response ID")
    args = parser.parse_args()
    rows = collect(args.directory)
    if not rows:
        raise SystemExit("No diagnostic receipts are present")
    metrics = {}
    private = {"arm", "call", "status", "contract", "usage", "reasoning_tokens", "memory_mib", "wall_seconds"}
    for arm in "ABCD":
        group = [row for row in rows if row["arm"] == arm]
        if not group:
            continue
        metrics[arm] = {
            "statuses": dict(Counter(row["status"] for row in group)),
            "contracts": dict(Counter(row["contract"] or "unavailable" for row in group)),
            "median_wall_seconds": round(median(row["wall_seconds"] for row in group), 2),
            "per_call": [{key: row[key] for key in sorted(private - {"arm"})} for row in group],
        }
    save(args.directory / "operational-metrics.json", metrics)
    Random(26791).shuffle(rows)
    blind = {f"response-{i:02d}": {key: val for key, val in row.items() if key not in private}
             for i, row in enumerate(rows, 1)}
    key = {f"response-{i:02d}": row["call"] for i, row in enumerate(rows, 1)}
    save(args.directory / "semantic-review-blind.json", blind)
    save(args.directory / "semantic-review-key.json", key)
    if args.grades:
        grades = read(args.grades)
        if grades.keys() != key.keys():
            raise ValueError("every blinded response needs an independent assessment")
        report = {arm: {dimension: Counter() for dimension in (*SEMANTIC_DIMENSIONS, "extraction_fidelity")}
                  for arm in metrics}
        for ident, grade in grades.items():
            for dimension, counts in report[key[ident][0]].items():
                value = grade[dimension]
                if value not in {"pass", "fail", "uncertain", "not_applicable", "unavailable"}:
                    raise ValueError(f"{ident}: invalid grade for {dimension}")
                counts[value] += 1
        save(args.directory / "independent-semantic-metrics.json", report)


if __name__ == "__main__":
    main()
