#!/usr/bin/env python3
"""Create a versioned benchmark repair without changing the original bundle."""
import argparse
import copy
import json
import shutil
from pathlib import Path

from briefgen.contracts import check_brief, digest, read, save
from briefgen.educational_quality import check_bundle


def apply_edits(value, edits):
    for edit in edits:
        path = edit["path"]
        node = value
        for part in path[:-1]:
            node = node[part]
        key = path[-1]
        if edit["op"] == "replace":
            node[key] = edit["value"]
        elif edit["op"] == "append":
            node[key].append(edit["value"])
        elif edit["op"] == "remove":
            del node[key]
        else:
            raise ValueError(f"unsupported edit: {edit['op']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--dest", required=True, type=Path)
    parser.add_argument("--patch", required=True, type=Path)
    parser.add_argument("--record", required=True, type=Path)
    args = parser.parse_args()
    original = read(args.source / "bundle.json")
    check_bundle(original)
    repaired = copy.deepcopy(original)
    patch = read(args.patch)
    apply_edits(repaired, patch["edits"])
    check_bundle(repaired)
    check_brief(repaired["request"], repaired["evidence"], repaired["brief"], mechanical_only=True)
    args.dest.mkdir(parents=True, exist_ok=True)
    retrieval = args.dest / "retrieval"
    if not retrieval.exists():
        shutil.copytree(args.source / "retrieval", retrieval)
    save(args.dest / "bundle.json", repaired)
    record = {
        "schema_version": "BenchmarkRepair/1",
        "source": str(args.source),
        "destination": str(args.dest),
        "defect": patch["defect"],
        "supporting_evidence": patch["supporting_evidence"],
        "repair": patch["repair"],
        "original_bundle_sha256": digest(original),
        "repaired_bundle_sha256": digest(repaired),
        "original_brief_sha256": digest(original["brief"]),
        "repaired_brief_sha256": digest(repaired["brief"]),
        "edits": patch["edits"],
    }
    save(args.record, record)
    print(json.dumps({key: record[key] for key in (
        "original_bundle_sha256", "repaired_bundle_sha256",
        "original_brief_sha256", "repaired_brief_sha256")}, indent=1))


if __name__ == "__main__":
    main()
