"""Test an outcome-premise witness on fresh blinded whole-brief cases."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import run


WITNESS = (
    "\n\nWhen an example or conclusion predicts a definite result, include one short premise check "
    "in your final answer after the verdict: state the relationship that governs the prediction "
    "and identify where the brief or authorized evidence fixes each input needed for that result. "
    "Inputs can be fixed by an explicit condition, a scope-supported assumption, or a relationship "
    "that makes their individual values irrelevant. If a necessary input is open, give a concrete "
    "alternative that respects all stated premises and changes the result. Judge a conditional "
    "conclusion under its actual condition. Keep the original standards for judging materiality "
    "and distinct citation-only repairs."
)
PACKETS_SHA = "62a5e72661a3e6e933708d0328929054be08ada2be508b8b6bead3669e93ca52"
KEY_SHA = "bc406075f7249c522ab9ab8f1185f83f9abd0f5f841d7e7fd5a6845bf9f1cb61"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "development", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    packets, key = (read(args.development / f"{name}.json") for name in ("packets", "key"))
    if digest(packets) != PACKETS_SHA or digest(key) != KEY_SHA:
        raise ValueError("transfer data differ from the pre-diagnostic commitment")
    if set(key) != set(packets):
        raise ValueError("transfer inventory mismatch")
    reference = read(args.reference / "runtime.json")
    settings = read(args.reference / "config.json")
    instruction = reference["instruction"]
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    for arm, prompt in (("baseline", instruction), ("witness", instruction + WITNESS)):
        run(args.root, args.out / arm, "deepseek", settings["context_tokens"], packets,
            instruction=prompt, reasoning_budget=settings["reasoning_budget"],
            completion_limit=settings["completion_reserve"], reasoning_effort=settings["reasoning_effort"],
            temperature=settings["temperature"], sample_process=True)


if __name__ == "__main__":
    main()
