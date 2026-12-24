"""Replay the eight frozen compact IQ2 successes on the controlled Q8 build."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import active_ref
from scripts.research_holistic import run, verify_replay
from scripts.research_premise_transfer import KEY_SHA, PACKETS_SHA


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "iq2", "historical-q8", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    iq2 = args.iq2 / "baseline"
    packets, key = read(iq2 / "packets.json"), read(args.iq2 / "grading-key.json")
    if (digest(packets), digest(key)) != (PACKETS_SHA, KEY_SHA):
        raise ValueError("compact replay does not match the frozen transfer inventory")
    history = read(args.historical_q8 / "runtime.json")
    historical_key = read(args.historical_q8 / "grading-key.json")
    if history["model"]["model"] != "deepseek-q8" or sum(map(active_ref, historical_key.values())) != 2:
        raise ValueError("expected the completed attempt on the active historical Q8 cases")
    read(args.historical_q8 / "summary.json")
    instruction = read(iq2 / "runtime.json")["instruction"]
    if instruction != history["instruction"]:
        raise ValueError("compact holistic instruction differs from the historical Q8 instruction")
    verify_replay(iq2, packets, instruction=instruction)
    ready = {label: read(iq2 / f"{label}.preflight.json") for label in key}
    config = read(iq2 / "config.json")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    run(args.root, args.out, "deepseek-q8", config["context_tokens"], packets, instruction=instruction,
        reasoning_budget=config["reasoning_budget"], completion_limit=config["completion_reserve"],
        reasoning_effort=config["reasoning_effort"], temperature=config["temperature"], sample_process=True,
        reference_preflights=ready, timeout_seconds=4200)


if __name__ == "__main__":
    main()
