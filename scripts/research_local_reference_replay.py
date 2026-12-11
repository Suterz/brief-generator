"""Replay the exact ready-to-grade Astra prompt on the installed local stack."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import messages_for, run, verify_replay


def matched_cases(reference, decision):
    requests = read(reference / "requests.json")
    key = read(reference / "grading-key.json")
    if (decision["requests_sha256"] != digest(requests)
            or decision["grading_key_sha256"] != digest(key)
            or decision["qualification"] not in {"provisional", "reliable"}):
        raise ValueError("local replay requires a frozen reference decision")
    topics = set(decision["local_topics"])
    if len(topics) != 2:
        raise ValueError("expected two matched historical pairs for the initial replay")
    chosen = {label: row for label, row in key.items()
              if row["split"] == "historical" and row["topic"] in topics
              and row.get("arm") == decision.get("arm")}
    if ({(row["topic"], row["variant"]) for row in chosen.values()} !=
            {(topic, variant) for topic in topics for variant in ("accepted", "flawed")}
            or len(chosen) != 4):
        raise ValueError("expected both variants of each frozen historical topic")
    system = {requests[label]["input"][0]["content"] for label in chosen}
    instruction, = system
    packets = {}
    for label in chosen:
        messages = requests[label]["input"]
        packet = json.loads(messages[1]["content"])
        if messages_for(packet, instruction) != messages:
            raise ValueError("cannot reproduce exact model-facing messages on the local harness")
        packets[label] = packet
    return instruction, packets, chosen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "decision", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--model", choices=("deepseek", "deepseek-q8", "qwen", "qwen38"), default="deepseek")
    parser.add_argument("--compare-stock", type=Path, metavar="TANDEM_RECEIPTS")
    parser.add_argument("--match-tandem", type=Path, metavar="IQ2_RECEIPTS")
    parser.add_argument("--stock-timeout", type=int, choices=(1200, 4200), default=1200)
    args = parser.parse_args()
    if args.stock_timeout != 1200 and not args.compare_stock:
        parser.error("--stock-timeout applies only to the stock runtime comparison")
    if (args.model == "deepseek-q8") != bool(args.match_tandem):
        parser.error("the DeepSeek Q8 comparison requires --match-tandem IQ2_RECEIPTS")
    decision = read(args.decision)
    instruction, packets, key = matched_cases(args.reference, decision)
    comparison = {}
    if args.compare_stock:
        if args.model != "deepseek":
            parser.error("--compare-stock requires the verified DeepSeek tandem baseline")
        key = {label: row for label, row in key.items() if row["topic"] == "01"}
        if len(key) != 2:
            raise ValueError("the installed-runtime comparison requires the matched acoustics pair")
        packets = {label: packets[label] for label in key}
        verify_replay(args.compare_stock, packets, instruction=instruction)
        comparison = {
            "deepseek_runtime": "stock-tandem-base",
            "reference_preflights": {label: read(args.compare_stock / f"{label}.preflight.json") for label in key},
            "timeout_seconds": args.stock_timeout,
        }
    if args.match_tandem:
        verify_replay(args.match_tandem, packets, instruction=instruction)
        comparison = {
            "reference_preflights": {label: read(args.match_tandem / f"{label}.preflight.json") for label in key},
            "timeout_seconds": 4200,
        }
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "reference.json", {"path": str(args.reference), **decision})
    save(args.out / "grading-key.json", key)
    settings = (
        {"reasoning_budget": 10000, "completion_limit": 11800, "reasoning_effort": "low"}
        if args.model in {"deepseek", "deepseek-q8"} else {"completion_limit": 16384}
    )
    run(args.root, args.out, args.model, 24576, packets, instruction=instruction,
        temperature=1.0, sample_process=True, **settings, **comparison)


if __name__ == "__main__":
    main()
