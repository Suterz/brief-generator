#!/usr/bin/env python3
"""Run the v8 brief reviewer over the frozen regression and delivered bundles."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from briefgen.reviewer_v8 import REVIEW_PROFILES, review_bundle, reviewer_fingerprint
from briefgen.runtime import Calls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tandem-root", type=Path, required=True)
    parser.add_argument("--only", default="")
    parser.add_argument("--budget", type=int, default=18000)
    parser.add_argument("--profile", choices=REVIEW_PROFILES, default="v8")
    args = parser.parse_args()

    cases = read(args.cases)
    only = {item for item in args.only.split(",") if item}
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "summary.json"
    summary = read(summary_path) if summary_path.exists() else {}
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"

    with Calls.for_tandem(out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        config = {"model": call.identity, "cases": str(args.cases), "cases_sha256": digest(cases),
                  "root": str(args.root), "budget": args.budget, "review_profile": args.profile,
                  "reviewer_sha256": reviewer_fingerprint(args.profile)}
        config_path = out / "config.json"
        if config_path.exists() and read(config_path) != config:
            raise ValueError("gate configuration changed; use a fresh run directory")
        save(config_path, config)
        for kind in ("flawed", "accepted"):
            expected = "reject" if kind == "flawed" else "accept"
            for topic, relative in sorted(cases[kind].items()):
                if only and topic not in only:
                    continue
                label = f"{topic}-{kind}"
                record_path = out / f"review-v8-{label}.json"
                directory = args.root / relative
                bundle = read(directory / "bundle.json")
                bundle_sha = digest(bundle)
                if record_path.exists():
                    record = read(record_path)
                    if record.get("bundle_sha256") != bundle_sha:
                        raise ValueError(f"{label}: receipt does not bind to the frozen bundle")
                else:
                    try:
                        verify_snapshots(bundle["evidence"], directory / "retrieval")
                        check_brief(bundle["request"], bundle["evidence"], bundle["brief"],
                                    mechanical_only=True)
                        record = review_bundle(out, call, bundle["request"], bundle["assignment"],
                                               bundle["evidence"], bundle["brief"], label,
                                                budget=args.budget, profile=args.profile)
                    except Exception as error:  # preserve the failure instead of losing the case
                        record = {"status": "reviewer_error", "decision": "reviewer_error",
                                  "findings": [], "errors": [{"kind": "harness_error",
                                                              "location": relative,
                                                              "observation": str(error)}],
                                  "brief_sha256": None,
                                  "model": getattr(call, "identity", None)}
                    record["bundle_sha256"] = bundle_sha
                    save(record_path, record)
                actual = record.get("decision", record.get("status", "reviewer_error"))
                entry = {
                    "topic": topic,
                    "kind": kind,
                    "path": relative,
                    "expected": expected,
                    "actual": actual,
                    "match": actual == expected,
                    "false_accept": expected == "reject" and actual == "accept",
                    "false_reject": expected == "accept" and actual == "reject",
                    "reviewer_error": actual == "reviewer_error",
                    "findings": len(record.get("findings", [])),
                    "errors": len(record.get("errors", [])),
                    "bundle_sha256": record.get("bundle_sha256"),
                    "brief_sha256": record.get("brief_sha256"),
                }
                summary[label] = entry
                save(summary_path, summary)
                print(json.dumps(entry, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
