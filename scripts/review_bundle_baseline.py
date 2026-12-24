#!/usr/bin/env python3
"""Replay the frozen brief reviewer against saved bundles.

This is a Stage 1 baseline harness. It does not modify the frozen bundles.
Every model call is checkpointed by briefgen.runtime.Calls.
"""
import argparse
import hashlib
import json
from pathlib import Path

from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from briefgen.runtime import Calls
from briefgen.educational_quality import check_bundle, check_manifest
from briefgen.semantic import SYNTH, packet_for, review


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tandem-root", type=Path, required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    cases = read(args.cases)
    check_manifest(cases)
    only = {item for item in args.only.split(",") if item}
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    summary_path = out / "baseline-summary.json"
    results = read(summary_path) if summary_path.exists() else {}

    with Calls.for_tandem(out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        skill = SYNTH / "semantic-review.md"
        save(out / "baseline-config.json", {
            "cases": str(args.cases),
            "root": str(args.root),
            "model": call.identity,
            "reviewer_skill": str(skill),
            "reviewer_skill_sha256": hashlib.sha256(skill.read_bytes()).hexdigest(),
        })
        for kind in ("flawed", "accepted"):
            for topic, relative in sorted(cases[kind].items()):
                if only and topic not in only:
                    continue
                label = f"{topic}-{kind}-base"
                verdict_path = out / f"verdict-{label}.json"
                if verdict_path.exists():
                    results[label] = read(verdict_path)
                    continue
                directory = args.root / relative
                bundle = read(directory / "bundle.json")
                check_bundle(bundle)
                request = bundle["request"]
                assignment = bundle["assignment"]
                pack = bundle["evidence"]
                brief = bundle["brief"]
                verify_snapshots(pack, directory / "retrieval")
                check_brief(request, pack, brief, mechanical_only=True)
                packet = packet_for(directory, request, assignment, pack, research_revision=1)
                try:
                    findings = review(out, call, packet, brief, label)
                    error = None
                except (ValueError, RuntimeError) as exc:
                    findings, error = [], str(exc)
                result = {
                    "topic": topic,
                    "kind": kind,
                    "path": relative,
                    "bundle_sha256": digest(bundle),
                    "brief_sha256": digest(brief),
                    "decision": "reviewer_error" if error else "reject" if findings else "accept",
                    "findings": findings,
                    "error": error,
                    "model": call.identity,
                }
                save(verdict_path, result)
                results[label] = result
                save(summary_path, results)
                print(json.dumps({key: result[key] for key in ("topic", "kind", "decision", "bundle_sha256")}),
                      flush=True)
    save(summary_path, results)


if __name__ == "__main__":
    main()
