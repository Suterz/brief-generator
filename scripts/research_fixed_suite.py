"""Exercise a fixed set of reviewer responsibilities on fresh development pairs."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_capacity import development_cases
from scripts.research_focused_review import COMMON, TASKS, utilization_summary
from scripts.research_holistic import run


FIXED_TASKS = (
    "plain_facts", "experimental_outcomes", "qualitative_links", "quantitative_relationships",
    "worked_examples", "declared_fact_bindings", "prose_bindings",
)
SUBJECTS = {"transport", "ergonomics"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out", "development"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    commitments = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
    development, development_key = development_cases(args.development, commitments["development"])
    key = {case: row for case, row in development_key.items() if row["subject"] in SUBJECTS}
    if len(key) != 4 or any(sum(row["subject"] == subject for row in key.values()) != 2 for subject in SUBJECTS):
        raise ValueError("fixed-suite screen requires both frozen counterpart pairs")
    packets = {case: development[case] for case in key}
    instructions = {task: f"{COMMON}\n\nVerification task: {TASKS[task]}" for task in FIXED_TASKS}
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    save(args.out / "config.json", {
        "tasks": list(FIXED_TASKS), "packets_sha256": digest(packets),
        "instruction_shas": {task: digest(text) for task, text in instructions.items()},
        "context": 24576, "reasoning_budget": 10000, "completion_limit": 11800, "effort": "low",
    })
    reports = {}
    completed = dict.fromkeys(packets, True)
    for task, instruction in instructions.items():
        print(f"starting fixed task {task}", flush=True)
        records = run(args.root, args.out / task, "deepseek", 24576, packets, instruction=instruction,
                      reasoning_budget=10000, completion_limit=11800, reasoning_effort="low")
        reports[task] = utilization_summary(records)
        completed = {case: ready and records[case]["scorable"] for case, ready in completed.items()}
        finished = len(reports) == len(FIXED_TASKS)
        save(args.out / "summary.json", {
            "complete": finished, "tasks": reports,
            "brief_capture_complete": completed if finished else None,
            "fully_captured_briefs": sum(completed.values()) if finished else None,
            "call_seconds": sum(row["call_seconds"] for row in reports.values()),
        })


if __name__ == "__main__":
    main()
