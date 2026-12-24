"""Run and score frozen unseen controls only after the full gate passes."""
import argparse
from pathlib import Path
import subprocess
import sys

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import ACTIVE_SHA, evaluation_policy
from briefgen.reviewer_v8 import reviewer_fingerprint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gate", "reserved", "root", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    gate = read(args.gate / "gate.json")
    config = read(args.gate / "config.json")
    profile = config["review_profile"]
    cases = read(Path(config["cases"]))
    if digest(cases) != ACTIVE_SHA:
        parser.error("validation requires the active v3 benchmark")
    policy = evaluation_policy(profile, cases)
    if (not gate["passed"] or gate["failures"] or len(gate["cases"]) != 33
            or gate.get("config_sha256") != digest(config)
            or config.get("reviewer_sha256") != reviewer_fingerprint(profile)):
        parser.error("unseen validation requires a full, passing gate from this reviewer")

    commitment = read(args.reserved / "commitment.json")
    packets = args.reserved / "packets.json"
    if digest(read(packets)) != commitment["packets_sha256"]:
        parser.error("unseen packets do not match their sealed commitment")
    args.out.mkdir(parents=True, exist_ok=False)
    runner = Path(__file__).with_name("review_scoped_controls.py")
    subprocess.run([sys.executable, str(runner), "--root", str(args.root),
                    "--out", str(args.out), "--cases", str(packets),
                    "--profile", profile, "--gate-config", str(args.gate / "config.json")], check=True)

    actual_config = read(args.out / "config.json")
    if any(actual_config.get(key) != config[key]
           for key in ("model", "review_profile", "reviewer_sha256")):
        parser.error("unseen run used a different reviewer or runtime than the full gate")
    if actual_config["packets_sha256"] != commitment["packets_sha256"]:
        parser.error("unseen run used different packets from the sealed commitment")
    key = read(args.reserved / "evaluation-key.json")
    if digest(key) != commitment["key_sha256"] or len(key) != commitment["count"]:
        parser.error("unseen labels do not match their sealed commitment")
    verdicts = {}
    for case, item in sorted(key.items()):
        result = read(args.out / f"review-v8-{case}.json")
        expected = {"supported": "accept", "unsupported": "reject"}[item["expected"]]
        if policy:
            expected = policy["unseen_dispositions"].get(f"{item['family']}:{item['expected']}", expected)
        verdicts[case] = {"expected": expected, "actual": result["decision"],
                          "match": result["decision"] == expected and not result["errors"]}
    passed = bool(verdicts) and all(row["match"] for row in verdicts.values())
    save(args.out / "validation.json", {
        "passed": passed, "gate_sha256": digest(gate), "commitment": commitment, "cases": verdicts,
        **({"evaluation_policy": policy["schema_version"]} if policy else {}),
    })
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
