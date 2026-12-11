"""Freeze fresh authored pairs for the decomposition transfer screen."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from random import Random

from briefgen import semantic
from briefgen.contracts import check_brief, digest, save, verify_snapshots
from scripts.research_benchmark import make_bundle, whole_packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    bank_type = parser.add_mutually_exclusive_group()
    bank_type.add_argument("--transfer", action="store_true", help="freeze the distinct four-role transfer bank")
    bank_type.add_argument("--validation", action="store_true", help="freeze the composed-candidate development bank")
    bank_type.add_argument("--scope-validation", action="store_true", help="freeze new scope and materiality controls")
    args = parser.parse_args()
    name = ("decomposition-scope-validation.tsv" if args.scope_validation else
            "decomposition-validation.tsv" if args.validation else
            "decomposition-transfer.tsv" if args.transfer else "decomposition-development.tsv")
    bank = Path(__file__).resolve().parents[1] / "benchmarks" / name
    rows = list(csv.reader((line for line in bank.read_text().splitlines() if not line.startswith("#")),
                           delimiter="\t"))
    if len(rows) != 4 or any(len(row) != 8 for row in rows):
        raise ValueError("expected four fixed development pairs")
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (args.out / "bundles").mkdir()
    jobs = [(row, valid) for row in rows for valid in (False, True)]
    Random(5331).shuffle(jobs)
    packets, key = {}, {}
    for index, (row, valid) in enumerate(jobs, 1):
        label = f"dev-{index:02}"
        subject, category, question, source, context, accepted, flawed, basis = row
        path = args.out / "bundles" / label
        raw_row = [subject, category, question, source, accepted, flawed, basis]
        bundle = make_bundle(path, raw_row, valid)
        if category == "example":
            request, evidence, assignment = (bundle[name] for name in ("request", "evidence", "assignment"))
            body = bundle["brief"]["content"]
            body["example"] = {
                "scenario": f"Hypothetical: {context}", "assumptions": "Use the scenario and the stated relationship.",
                "steps": ["step-1"], "origin": ["s1"], "result": accepted if valid else flawed,
                "limits": "This case illustrates the stated comparison.",
            }
            body["conclusion"]["explanation"] = "Use the governing relationship to compare the two outcomes."
            brief = semantic.make_brief(request, evidence, body, 1)
            check_brief(request, evidence, brief, mechanical_only=True)
            verify_snapshots(evidence, path / "retrieval")
            bundle = semantic.bundle_for(request, assignment, evidence, brief)
            save(path / "bundle.json", bundle)
        packets[label] = whole_packet(bundle)
        key[label] = {"subject": subject, "category": category, "valid_claim": accepted, "decisive_basis": basis,
                      "bundle_sha256": digest(bundle), "expected": "accept" if valid else
                      "citation_repair" if category == "citation" else "material_correction"}
    save(args.out / "packets.json", packets)
    save(args.out / "key.json", key)
    save(args.out / "commitment.json", {"bank_sha256": digest(rows), "packets_sha256": digest(packets),
         "key_sha256": digest(key), "split": "development",
         "balance": dict(Counter(row["expected"] for row in key.values()))})


if __name__ == "__main__":
    main()
