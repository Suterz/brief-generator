#!/usr/bin/env python3
"""Run the v8 brief reviewer over the frozen regression and delivered bundles."""
import argparse
import json
from pathlib import Path

from briefgen import semantic
from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from briefgen.educational_quality import check_bundle, evaluation_policy, expected_decision
from briefgen.reviewer_v8 import REVIEW_PROFILES, review_bundle, reviewer_fingerprint
from briefgen.runtime import Calls


def without_citations(value):
    if isinstance(value, dict):
        return {key: without_citations(child) for key, child in value.items()
                if key not in {"evidence_ids", "fact_ids", "origin"}}
    if isinstance(value, list):
        return [without_citations(child) for child in value]
    return value


def verify_citation_repair(out, call, directory, bundle, record):
    """Exercise frozen-evidence repair in an isolated copy of the control."""
    out.mkdir(exist_ok=True)
    path = out / "verification.json"
    original_hash = digest(bundle)
    if path.exists():
        saved = read(path)
        if saved["original_sha256"] != original_hash or (
                saved["passed"] and saved["repaired_sha256"] != digest(read(out / "bundle.json"))):
            raise ValueError("citation-repair receipt no longer matches its bundles")
        return saved
    retrieval = out / "retrieval"
    if not retrieval.is_symlink():
        retrieval.symlink_to((directory / "retrieval").resolve(), target_is_directory=True)
    if retrieval.resolve() != (directory / "retrieval").resolve():
        raise ValueError("citation control must use its frozen snapshots")
    isolated = Calls(out, call.runtime, call.weights, call.lease)
    isolated.identity, isolated.endpoint = call.identity, call.endpoint

    def re_review(run_out, run_call, packet, brief, label):
        if brief == bundle["brief"]:
            return record["findings"]
        result = review_bundle(run_out, run_call, bundle["request"], bundle["assignment"],
                               bundle["evidence"], brief, label, profile="educational")
        if result["decision"] not in {"accept", "reject", "repair"}:
            raise semantic.Stop(result["decision"], "Repair did not get a content verdict")
        return result["findings"]

    report = {"original_sha256": original_hash, "passed": False}
    try:
        repaired = semantic.run(out, isolated, bundle["request"], bundle["assignment"], record["findings"],
                                previous=bundle, candidate_reviewer=re_review, frozen_research=True)
        save(out / "bundle.json", repaired)
        report["repaired_sha256"] = digest(repaired)
        report["passed"] = (repaired["evidence"] == bundle["evidence"]
                            and repaired["request"] == bundle["request"]
                            and repaired["assignment"] == bundle["assignment"]
                            and repaired["brief"]["content"] != bundle["brief"]["content"]
                            and without_citations(repaired["brief"]["content"]) ==
                            without_citations(bundle["brief"]["content"]))
    except (semantic.Stop, ValueError, RuntimeError, OSError) as error:
        report["reason"] = str(error)
    save(path, report)
    return report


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
    policy = evaluation_policy(args.profile, cases)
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
        if policy:
            config["evaluation_policy_sha256"] = digest(policy)
        config_path = out / "config.json"
        if config_path.exists() and read(config_path) != config:
            raise ValueError("gate configuration changed; use a fresh run directory")
        save(config_path, config)
        for kind in ("flawed", "accepted"):
            for topic, relative in sorted(cases[kind].items()):
                if only and topic not in only:
                    continue
                label = f"{topic}-{kind}"
                expected = expected_decision(policy, kind, topic)
                record_path = out / f"review-v8-{label}.json"
                directory = args.root / relative
                bundle = read(directory / "bundle.json")
                check_bundle(bundle)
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
                repair = (verify_citation_repair(out / f"repair-v8-{label}", call, directory, bundle, record)
                          if expected == actual == "repair" else None)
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
                if repair is not None:
                    entry["repair_passed"] = repair["passed"]
                summary[label] = entry
                save(summary_path, summary)
                print(json.dumps(entry, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
