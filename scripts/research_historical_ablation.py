"""Replay two measured failure points on the same historical whole briefs."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_fixed_findings import FRAGMENT_OUTPUT, OUTPUT, PROSE_SCOPE, decide, parse_findings, with_fragments
from scripts.research_focused_review import COMMON, TASKS
from scripts.research_holistic import frozen_cases, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("root", "manifest", "prior", "out"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    args = parser.parse_args()
    packets, key = frozen_cases(args.root, read(args.manifest), "28")
    if (read(args.prior / "grading-key.json") != key
            or read(args.prior / "config.json")["packets_sha256"] != digest(packets)):
        raise ValueError("historical pair does not match the prior screen")
    retained = read(args.prior / "task-results.json")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    new_seconds = 0
    for task in ("declared_fact_bindings", "prose_bindings"):
        out = args.out / task
        if task == "declared_fact_bindings":
            prepared = {case: with_fragments(packet) for case, packet in packets.items()}
            active = {case: value[0] for case, value in prepared.items()}
            fragments_for = {case: value[1] for case, value in prepared.items()}
            instruction = f"{COMMON}\n\nVerification task: {TASKS[task]}\n\n{FRAGMENT_OUTPUT}"
        else:
            active, fragments_for = packets, {}
            instruction = f"{COMMON}\n\nVerification task: {TASKS[task]}\n{PROSE_SCOPE}\n\n{OUTPUT}"
        metrics = run(args.root, out, "deepseek", 24576, active, instruction=instruction,
                      reasoning_budget=10000, completion_limit=11800, reasoning_effort="low")
        if read(out / "runtime.json")["model"] != read(args.prior / task / "runtime.json")["model"]:
            raise ValueError(f"{task}: runtime differs from the historical canary")
        for case, capture in metrics.items():
            seconds = capture.get("wall_seconds", 0)
            new_seconds += seconds
            result = {"verified": capture["scorable"], "findings": [], "call_seconds": seconds}
            if capture["scorable"]:
                text = read(out / f"{case}.response.json")["choices"][0]["message"]["content"]
                try:
                    result["findings"] = parse_findings(text, packets[case], fragments=fragments_for.get(case))
                except ValueError as error:
                    result.update(verified=False, error=str(error))
            else:
                result["error"] = capture["status"]
            retained[case][task] = result
        save(args.out / "task-results.json", retained)
    save(args.out / "summary.json", {
        "prior": str(args.prior), "new_call_seconds": new_seconds,
        "call_seconds": sum(row["call_seconds"] for results in retained.values() for row in results.values()),
        "dispositions": {case: decide(results.values()) for case, results in retained.items()},
    })


if __name__ == "__main__":
    main()
