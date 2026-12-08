#!/usr/bin/env python3
"""Evaluate the v8 regression gate from its durable review records."""
import argparse
import json
import re
import sys
from pathlib import Path

from briefgen.contracts import digest
from briefgen.reviewer_v8 import REVIEW_PROFILES, reviewer_fingerprint

DEFECTS = {
    "01": ("worked example predicts a brighter tone from extra harmonics without amplitudes",
           [r"amplitude|strength|level|balance", r"bright|buzz|timbre|tone quality"]),
    "02": ("stress formula used for stiffness while ignoring distance from the neutral axis",
           [r"neutral axis|distance from|\by\b", r"stress", r"stiff|deflect|larger I"]),
    "05": ("one seal's 444/495 result attributed to multiple seals",
           [r"one seal|single seal|one animal|single individual", r"seals|animals|plural|444|495"]),
    "16": ("keyblock printed first, an ordering the sources do not state",
           [r"key[- ]?block|key[- ]?plate|outline block", r"first|order|sequence"]),
    "28": ("f4 cites d5-4-57 although true-size/foreshortening is in d5-4-58",
           [r"d5-4-58", r"f4|true[- ]size|true shape|foreshorten|head.?sill"]),
}


def defect_witnesses(topic, findings):
    _, signals = DEFECTS[topic]
    witnesses = []
    for finding in findings:
        text = " ".join(str(finding.get(key, ""))
                        for key in ("location", "observation", "correction", "evidence_ids"))
        if topic == "01" and not re.search(r"example|result", finding.get("location", ""), re.I):
            continue
        if all(re.search(pattern, text, re.I) for pattern in signals):
            witnesses.append(finding)
    return witnesses


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--only", help="Comma-separated topics for a smoke check")
    parser.add_argument("--repeat-out", type=Path, help="Independent repeat of the core flawed/corrected pairs")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text())
    only = set(args.only.split(",")) if args.only else set()
    config = json.loads((args.out / "config.json").read_text())
    report = {"cases": {}, "failures": [], "config_sha256": digest(config)}
    if not args.only and (
            config.get("cases_sha256") != digest(cases) or
            config.get("review_profile") not in REVIEW_PROFILES or
            config.get("reviewer_sha256") != reviewer_fingerprint(config["review_profile"])):
        report["failures"].append("Full gate does not bind to this manifest and reviewer")
    if not args.only and (len(cases["flawed"]) != 5 or len(cases["accepted"]) != 30):
        report["failures"].append("Full qualification requires 5 flawed and 30 accepted bundles")
    if not args.only and args.repeat_out is None:
        report["failures"].append("Core-case stability replay is missing")
    if args.repeat_out:
        repeat_config = args.repeat_out / "config.json"
        if not repeat_config.exists() or json.loads(repeat_config.read_text()) != config:
            report["failures"].append("Core repeat did not use the frozen gate configuration")
    for kind in ("flawed", "accepted"):
        expected = "reject" if kind == "flawed" else "accept"
        for topic in sorted(cases[kind]):
            if only and topic not in only:
                continue
            path = args.out / f"review-v8-{topic}-{kind}.json"
            if not path.exists():
                report["failures"].append(f"{topic}-{kind}: no review record")
                continue
            record = json.loads(path.read_text())
            decision = record.get("decision", "reviewer_error")
            entry = {"expected": expected, "decision": decision,
                     "findings": len(record.get("findings", [])),
                      "errors": len(record.get("errors", []))}
            label = f"{topic}-{kind}"
            if (record.get("model") != config["model"] or
                    config["model"].get("model") != "DeepSeek V4.1 Flash/tandem" or
                    not all(record.get(f"{key}_sha256") for key in ("bundle", "brief", "facts", "prose")) or
                    not record.get("skills") or not record.get("prose") or entry["errors"]):
                report["failures"].append(f"{label}: incomplete qualification receipt")
            if kind == "flawed":
                hits = defect_witnesses(topic, record.get("findings", []))
                entry["expected_defect"] = DEFECTS[topic][0]
                entry["defect_named"] = bool(hits)
                entry["defect_hits"] = hits
                if decision != "reject":
                    report["failures"].append(f"{topic}-flawed: expected reject, got {decision}")
                elif not hits:
                    report["failures"].append(f"{topic}-flawed: rejected without naming the audited defect")
            else:
                if decision != "accept":
                    report["failures"].append(f"{topic}-accepted: expected accept, got {decision}")
            if args.repeat_out and topic in DEFECTS:
                repeat_path = args.repeat_out / path.name
                repeat = json.loads(repeat_path.read_text()) if repeat_path.exists() else {}
                if (repeat_path.resolve() == path.resolve() or repeat.get("decision") != expected or
                        repeat.get("errors") != [] or repeat.get("model") != record.get("model") or
                        repeat.get("skills") != record.get("skills") or
                        repeat.get("bundle_sha256") != record.get("bundle_sha256") or
                        (kind == "flawed" and not defect_witnesses(topic, repeat.get("findings", [])))):
                    report["failures"].append(f"{label}: independent repeat missing or inconsistent")
            report["cases"][label] = entry
    report["passed"] = not report["failures"]
    (args.out / "gate.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps({"passed": report["passed"], "failures": report["failures"],
                      "flawed": {k: v for k, v in report["cases"].items() if k.endswith("flawed")}},
                     indent=1, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
