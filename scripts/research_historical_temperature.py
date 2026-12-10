"""Test one sampling change on the historical qualitative task."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_fixed_findings import decide, parse_findings
from scripts.research_holistic import frozen_cases, run, verify_replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("root", "manifest", "prior", "out"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    args = parser.parse_args()
    task = "qualitative_links"
    reference = args.prior / task
    config = read(reference / "config.json")
    old = read(reference / "metrics.json")
    runtime = read(reference / "runtime.json")
    packets, key = frozen_cases(args.root, read(args.manifest), "02")
    if (read(args.prior / "grading-key.json") != key
            or config["packets_sha256"] != digest(packets)
            or config.get("temperature", 0) != 0
            or not any(not row["scorable"] and row.get("reasoning_tokens") == config["reasoning_budget"]
                       for row in old.values())):
        raise ValueError("expected original matched qualitative pair with a capped greedy trace")
    instruction = runtime["instruction"]
    verify_replay(reference, packets, instruction=instruction)
    retained = read(args.prior / "task-results.json")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    capture = args.out / task
    metrics = run(args.root, capture, config["model"], config["context_tokens"], packets,
                  instruction=instruction, reasoning_budget=config["reasoning_budget"],
                  completion_limit=config["completion_reserve"], reasoning_effort=config["reasoning_effort"],
                  temperature=1.0)
    if read(capture / "runtime.json")["model"] != runtime["model"]:
        raise ValueError("sampling comparison changed model or runtime")
    for case, metric in metrics.items():
        result = {"verified": metric["scorable"], "findings": [], "call_seconds": metric.get("wall_seconds", 0)}
        if metric["scorable"]:
            text = read(capture / f"{case}.response.json")["choices"][0]["message"]["content"]
            try:
                result["findings"] = parse_findings(text, packets[case])
            except ValueError as error:
                result.update(verified=False, error=str(error))
        else:
            result["error"] = metric["status"]
        retained[case][task] = result
    save(args.out / "task-results.json", retained)
    save(args.out / "summary.json", {
        "prior": str(args.prior), "task": task, "temperature": 1.0,
        "new_call_seconds": sum(row.get("wall_seconds", 0) for row in metrics.values()),
        "dispositions": {case: decide(rows.values()) for case, rows in retained.items()},
    })


if __name__ == "__main__":
    main()
