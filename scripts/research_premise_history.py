"""Stress-test the frozen premise intervention on historical full-length briefs."""
import argparse
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import frozen_cases, run, verify_replay
from scripts.research_premise_transfer import WITNESS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "manifest", "reference", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    original = read(args.reference / "runtime.json")
    settings = read(args.reference / "config.json")
    instruction = original["instruction"]
    packets, index = frozen_cases(args.root, read(args.manifest), "01,02,05,16,28")
    key = {label: row for label, row in index.items() if row["topic"] in {"01", "02"}}
    acoustics = {label: packets[label] for label, row in key.items() if row["topic"] == "01"}
    verify_replay(args.reference, acoustics, instruction=instruction)
    chosen = {label: packets[label] for label in key}
    beams = {label: chosen[label] for label, row in key.items() if row["topic"] == "02"}
    if len(acoustics) != 2 or len(beams) != 2:
        raise ValueError("expected both acoustics and corrugation variants")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    for arm, prompt, selected in (("baseline", instruction, beams), ("witness", instruction + WITNESS, chosen)):
        run(args.root, args.out / arm, "deepseek", settings["context_tokens"], selected,
            instruction=prompt, reasoning_budget=settings["reasoning_budget"],
            completion_limit=settings["completion_reserve"], reasoning_effort=settings["reasoning_effort"],
            temperature=settings["temperature"], sample_process=True)


if __name__ == "__main__":
    main()
