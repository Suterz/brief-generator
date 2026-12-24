"""Stress-test the frozen premise intervention on historical full-length briefs."""
import argparse
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import frozen_cases, run
from scripts.research_premise_transfer import WITNESS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "manifest", "reference", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    original = read(args.reference / "runtime.json")
    settings = read(args.reference / "config.json")
    instruction = original["instruction"]
    packets, index = frozen_cases(args.root, read(args.manifest), "02,05,16,28")
    key = {label: row for label, row in index.items() if row["topic"] == "02"}
    chosen = {label: packets[label] for label in key}
    if len(chosen) != 2:
        raise ValueError("expected both corrugation variants")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    for arm, prompt, selected in (("baseline", instruction, chosen), ("witness", instruction + WITNESS, chosen)):
        run(args.root, args.out / arm, "deepseek", settings["context_tokens"], selected,
            instruction=prompt, reasoning_budget=settings["reasoning_budget"],
            completion_limit=settings["completion_reserve"], reasoning_effort=settings["reasoning_effort"],
            temperature=settings["temperature"], sample_process=True)


if __name__ == "__main__":
    main()
