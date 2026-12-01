"""Mechanical identifiers and replay of a saved assignment response."""
import argparse
from pathlib import Path

from .contracts import ASSIGNMENT, digest, read, save, validate


def assignment_with_ids(output):
    rows = output["requirements"]
    labels = [row["id"] for row in rows if "id" in row]
    if len({label.casefold() for label in labels}) != len(labels):
        raise ValueError("ambiguous generated requirement IDs")
    return validate(ASSIGNMENT, {**output, "requirements": [
        {"id": f"req-{index}", "question": row["question"]} for index, row in enumerate(rows, 1)
    ]})


def main():
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saved_run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.saved_run
    packet = read(source / "evaluate-01.input.json")
    raw = read(source / "evaluate-01.response.json")
    choice, = raw["choices"]
    if choice["finish_reason"] != "stop" or digest(packet["packet"]) != packet["call"]["input_sha256"]:
        raise ValueError("incomplete or mismatched saved assignment")
    original = json.loads(choice["message"]["content"])
    recovered = assignment_with_ids(original)
    args.output.mkdir(parents=True, exist_ok=False)
    save(args.output / "protocol-recovery.json", {
        "source_run": str(source.resolve()), "source_call": packet["call"], "response_sha256": digest(raw),
        "id_mapping": dict(zip([row["id"] for row in original["requirements"]],
                               [row["id"] for row in recovered["requirements"]], strict=True)),
        "new_model_calls": 0, "original_outcome": read(source / "terminal.json"),
    })
    save(args.output / "research-assignment.json", recovered)


if __name__ == "__main__":
    main()
