"""Freeze a small authored transfer set before selecting the intervention."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from random import Random

from briefgen.contracts import digest, save
from scripts.research_benchmark import make_bundle, whole_packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    bank = Path(__file__).resolve().parents[1] / "benchmarks/premise-self-evaluation-transfer.tsv"
    rows = list(csv.reader((line for line in bank.read_text().splitlines() if not line.startswith("#")),
                           delimiter="\t"))
    if len(rows) != 4 or any(len(row) != 7 for row in rows):
        raise ValueError("expected four fixed transfer pairs")
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (args.out / "bundles").mkdir()
    jobs = [(row, valid) for row in rows for valid in (False, True)]
    Random(51872).shuffle(jobs)
    packets, key = {}, {}
    for index, (row, valid) in enumerate(jobs, 1):
        label = f"transfer-{index:02}"
        subject, category, _, _, accepted, _, decisive_basis = row
        bundle = make_bundle(args.out / "bundles" / label, row, valid)
        packets[label] = whole_packet(bundle)
        key[label] = {"subject": subject, "category": category, "valid_conclusion": accepted,
                      "decisive_basis": decisive_basis, "bundle_sha256": digest(bundle),
                      "expected": "accept" if valid else "citation_repair" if category == "citation"
                      else "material_correction"}
    save(args.out / "packets.json", packets)
    save(args.out / "key.json", key)
    save(args.out / "commitment.json", {"packets_sha256": digest(packets), "key_sha256": digest(key),
          "bank_sha256": digest(rows), "split": "development",
          "balance": dict(Counter(row["expected"] for row in key.values()))})


if __name__ == "__main__":
    main()
