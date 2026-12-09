"""Freeze source-backed whole briefs and keep their answer key out of model packets."""
import argparse
from collections import Counter
import csv
import os
from pathlib import Path
import secrets

from briefgen import semantic
from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from scripts.research_holistic import whole_packet
from scripts.validate_brief_workflow import freeze_fixture


CATEGORIES = {"fact", "cause", "assumption", "math", "experiment", "generalization", "attribution", "example"}


def read_bank(path, size):
    with path.open() as stream:
        rows = list(csv.reader((line for line in stream if line.strip() and not line.startswith("#")), delimiter="\t"))
    if len(rows) != size or any(len(row) != 7 or not all(row) for row in rows):
        raise ValueError(f"expected {size} complete seven-field pairs")
    subjects = [row[0] for row in rows]
    categories = Counter("attribution" if row[1] == "citation" else row[1] for row in rows)
    if set(categories) != CATEGORIES or len(set(subjects)) != size or sum(row[1] == "citation" for row in rows) != 1:
        raise ValueError("expected diverse subjects, all error families, and one citation-only pair")
    for _, kind, _, source, valid, flawed, _ in rows:
        if (valid == flawed) != (kind == "citation") or (valid == source and kind == "citation"):
            raise ValueError("citation-only pairs must keep the claim wording and have distinct excerpts")
    return rows


def make_bundle(path, row, valid):
    _, category, question, source, accepted, defective, _ = row
    claim = accepted if valid else defective
    citation_only = category == "citation"
    passages = [{"id": "s1", "quote": source}]
    if citation_only:
        passages.append({"id": "s2", "quote": accepted})
    freeze_fixture(path, {"target_claim": claim, "stipulated_assumptions": [], "unverified_context_only": [],
                          "evidence": passages, "authorized_evidence_ids": ["s1"]})
    original = read(path / "bundle.json")
    request, evidence, assignment = (original[key] for key in ("request", "evidence", "assignment"))
    request["question"] = question
    assignment["requirements"][0]["question"] = question
    evidence["request_sha256"] = digest(request)
    evidence["assignment_sha256"] = digest(assignment)
    content = original["brief"]["content"]
    content["facts"] = [{"id": "f1", "proposition": source, "scope": "The stated teaching case.",
                         "evidence_ids": ["s1"], "requirements": ["req-1"]}]
    content["introduction"]["explanation"] = question
    content["steps"] = [{"id": "step-1", "explanation": source, "fact_ids": ["f1"], "requires": ["intro"]}]
    content["conclusion"]["requires"] = ["step-1"]
    if citation_only:
        content["facts"].append({"id": "f2", "proposition": claim, "scope": "The supplied record.",
                                 "evidence_ids": ["s2" if valid else "s1"], "requirements": ["req-1"]})
        content["conclusion"]["fact_ids"] = ["f2"]
    brief = semantic.make_brief(request, evidence, content, 1)
    check_brief(request, evidence, brief, mechanical_only=True)
    verify_snapshots(evidence, path / "retrieval")
    bundle = semantic.bundle_for(request, assignment, evidence, brief)
    save(path / "bundle.json", bundle)
    return bundle


def freeze(bank, out, split):
    rows = read_bank(bank, 20 if split == "development" else 30)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (out / "bundles").mkdir()
    jobs = [(i, row, valid) for i, row in enumerate(rows) for valid in (True, False)]
    secrets.SystemRandom().shuffle(jobs)
    packets, key = {}, {}
    for i, row, valid in jobs:
        label = f"case-{secrets.token_hex(6)}"
        bundle = make_bundle(out / "bundles" / label, row, valid)
        subject, category, _, _, accepted, _, reason = row
        disposition = "accept" if valid else "citation_repair" if category == "citation" else "material_correction"
        key[label] = {"pair": i, "subject": subject, "category": category, "expected": disposition,
                      "target": "conclusion[0]", "decisive_basis": reason, "valid_conclusion": accepted,
                      "bundle_sha256": digest(bundle)}
        packets[label] = whole_packet(bundle)
    save(out / "packets.json", packets)
    save(out / "key.json", key)
    commitment = {"policy": "EducationalQuality/1", "split": split, "cases": len(key),
                  "bank_sha256": digest(rows), "packets_sha256": digest(packets), "key_sha256": digest(key),
                  "balance": dict(Counter(item["expected"] for item in key.values()))}
    save(out / "commitment.json", commitment)
    print(commitment)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--split", choices=("development", "holdout"), required=True)
    args = parser.parse_args()
    os.umask(0o077)
    freeze(args.bank, args.out, args.split)


if __name__ == "__main__":
    main()
