"""Replay the exact ready-to-grade Astra prompt on the installed local stack."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import messages_for, run


def matched_cases(reference, decision):
    requests = read(reference / "requests.json")
    key = read(reference / "grading-key.json")
    if (decision["requests_sha256"] != digest(requests)
            or decision["grading_key_sha256"] != digest(key)
            or decision["qualification"] not in {"provisional", "reliable"}):
        raise ValueError("local replay requires a frozen reference decision")
    chosen = {label: row for label, row in key.items()
              if row["split"] == "historical" and row["topic"] in {"01", "28"}}
    if ({(row["topic"], row["variant"]) for row in chosen.values()} !=
            {("01", "accepted"), ("01", "flawed"), ("28", "accepted"), ("28", "flawed")}
            or len(chosen) != 4):
        raise ValueError("expected the four original historical comparison cases")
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
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    decision = read(args.decision)
    instruction, packets, key = matched_cases(args.reference, decision)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "reference.json", {"path": str(args.reference), **decision})
    save(args.out / "grading-key.json", key)
    run(args.root, args.out, "deepseek", 24576, packets, instruction=instruction,
        reasoning_budget=10000, completion_limit=11800, reasoning_effort="low",
        temperature=1.0, sample_process=True)


if __name__ == "__main__":
    main()
