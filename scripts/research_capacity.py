"""Verify expanded context on real development packets without opening a holdout."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_focused_review import COMMON, TASKS
from scripts.research_holistic import frozen_cases, run, verify_replay


def development_cases(where, commitment):
    receipt = read(where / "commitment.json")
    if receipt["split"] != "development" or any(receipt[key] != value for key, value in commitment.items()):
        raise ValueError("capacity analysis may only use the frozen development split")
    packets, key = read(where / "packets.json"), read(where / "key.json")
    if digest(packets) != commitment["packets_sha256"] or digest(key) != commitment["key_sha256"]:
        raise ValueError("development packets or grading key are not frozen inputs")
    return packets, key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out", "manifest", "reference", "development"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--context", type=int, choices=(24576, 32768, 65536), default=24576)
    args = parser.parse_args()
    reference = read(args.reference / "config.json")
    if (reference["model"], reference["reasoning_effort"], reference["reasoning_budget"],
            reference["completion_reserve"]) != ("deepseek", "low", 10000, 11800):
        raise ValueError("reference must be the measured native quantitative cap probe")

    manifest = read(args.manifest)
    prior_packets, prior_key = frozen_cases(args.root, manifest, "01,02,05,16,28")
    prior_id, = (case for case, row in prior_key.items() if row["topic"] == "02" and row["variant"] == "accepted")
    packets = {prior_id: prior_packets[prior_id]}
    key = {prior_id: prior_key[prior_id]}
    instruction = f"{COMMON}\n\nVerification task: {TASKS['quantitative_relationships']}"
    verify_replay(args.reference, packets, instruction=instruction)

    commitments = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
    development, development_key = development_cases(args.development, commitments["development"])
    discount_pair = [case for case, row in development_key.items() if row["subject"] == "personal-finance"]
    if len(discount_pair) != 2:
        raise ValueError("expected one predetermined transfer pair")
    for case in sorted(discount_pair):
        packets[case] = development[case]
        key[case] = development_key[case]

    historical, _ = frozen_cases(args.root, manifest, "all")
    sizing = {**{f"historical/{case}": packet for case, packet in historical.items()},
              **{f"development/{case}": packet for case, packet in development.items()}}
    args.out.mkdir(parents=True, exist_ok=True)
    save(args.out / "grading-key.json", key)
    run(args.root, args.out, "deepseek", args.context, packets, instruction=instruction,
        reasoning_budget=10000, completion_limit=11800, reasoning_effort="low", sizing_packets=sizing)


if __name__ == "__main__":
    main()
