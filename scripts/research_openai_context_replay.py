"""Compare exact holistic replay with one contextual-reading intervention."""
import argparse
import os
from pathlib import Path
import random

from briefgen.contracts import read, save
from scripts.research_capacity import development_cases
from scripts.research_holistic import messages_for
from scripts.research_openai_baseline import INSTRUCTION, reserve_and_run
from scripts.research_openai_r1 import OUTPUT_LIMIT, payload_for


CHECK = (
    "\n\nAfter the verdict heading, state one concise sentence describing what a learner would "
    "take from the complete brief, including any scope or premise that controls the conclusion. "
    "Before choosing a material correction, compare that reading with the exact claim and its "
    "evidence: name the concrete false inference the brief supports at that scope. A conceivable "
    "misreading that discards an applicable qualification is insufficient. A correct reading of "
    "the lesson does not excuse a false assertion at its actual scope or a missing citation binding."
)
SUBJECTS = {"music", "transport", "ergonomics", "urban-geography"}


def freeze(reference, development):
    prior_key = read(reference / "grading-key.json")
    prior_requests = read(reference / "requests.json")
    commitments = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
    packets, dev_key = development_cases(development, commitments["development"])
    fresh = {case: row for case, row in dev_key.items() if row["subject"] in SUBJECTS}
    historical = {case: row for case, row in prior_key.items()
                  if row["split"] == "historical" and row["topic"] in {"05", "16"}}
    if len(fresh) != 8 or len(historical) != 4 or set(fresh) & set(prior_key):
        raise ValueError("expected four untouched development pairs and two historical repeat pairs")
    panel = []
    for case, row in (fresh | historical).items():
        payload = prior_requests[case] if case in historical else payload_for(
            messages_for(packets[case], INSTRUCTION), OUTPUT_LIMIT)
        system, user = payload["input"]
        if system != {"role": "system", "content": INSTRUCTION}:
            raise ValueError("historical repeat instruction changed")
        adapted = {**payload, "input": [{**system, "content": INSTRUCTION + CHECK}, user]}
        metadata = {**row, "original_case": case, "split": "historical" if case in historical else "development"}
        panel.extend([(payload, {**metadata, "arm": "exact"}),
                      (adapted, {**metadata, "arm": "context_reading"})])
    random.Random(295743).shuffle(panel)
    requests, key = {}, {}
    for index, (request, row) in enumerate(panel, 1):
        label = f"reading-{index:02}"
        requests[label], key[label] = request, row
    return requests, key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "development", "out", "ledger"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    requests, key = freeze(args.reference, args.development)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    save(args.out / "requests.json", requests)
    reserve_and_run(args.ledger, args.out, requests)


if __name__ == "__main__":
    main()
