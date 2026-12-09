"""Screen missing reviewer responsibilities and exercise the longest sized brief."""
import argparse
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_capacity import development_cases
from scripts.research_focused_review import COMMON, TASKS, utilization_summary
from scripts.research_holistic import frozen_cases, run


PANELS = {"plain_facts": "geography", "qualitative_links": "weather", "prose_bindings": "library-science"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out", "manifest", "sizing-run", "development"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    prior = read(args.sizing_run / "config.json")
    if (prior["model"], prior["context_tokens"], prior["reasoning_effort"],
            prior["reasoning_budget"], prior["completion_reserve"]) != ("deepseek", 24576, "low", 10000, 11800):
        raise ValueError("coverage requires the measured 24K capacity configuration")
    commitments = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
    development, development_key = development_cases(args.development, commitments["development"])
    historical, historical_key = frozen_cases(args.root, read(args.manifest), "all")
    sizes = read(args.sizing_run / "sizing.json")
    long_case = max(historical, key=lambda label: sizes[f"historical/{label}"]["rendered_tokens"])
    panels = {"declared_fact_bindings": ({long_case: historical[long_case]}, {long_case: historical_key[long_case]})}
    for task, subject in PANELS.items():
        key = {case: row for case, row in development_key.items() if row["subject"] == subject}
        if len(key) != 2:
            raise ValueError(f"{subject}: coverage requires its frozen counterpart pair")
        panels[task] = ({case: development[case] for case in key}, key)
    reports = {}
    args.out.mkdir(parents=True, exist_ok=True)
    for task, (packets, key) in panels.items():
        target = args.out / task
        target.mkdir(exist_ok=True)
        save(target / "grading-key.json", key)
        records = run(args.root, target, "deepseek", 24576, packets,
                      instruction=f"{COMMON}\n\nVerification task: {TASKS[task]}",
                      reasoning_budget=10000, completion_limit=11800, reasoning_effort="low", sample_process=True)
        reports[task] = utilization_summary(records)
        save(args.out / "summary.json", {"complete": len(reports) == len(panels), "tasks": reports})


if __name__ == "__main__":
    main()
