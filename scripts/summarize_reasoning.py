"""Summarize operational measures and prepare a blinded semantic review."""
from argparse import ArgumentParser
from collections import Counter
import csv
from datetime import datetime
from pathlib import Path
from random import Random
from statistics import median

from briefgen.contracts import read, save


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


if __name__ == "__main__":
    main()
