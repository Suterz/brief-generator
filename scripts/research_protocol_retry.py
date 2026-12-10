"""Replay one complete but invalid development response without changing the model task."""
import argparse
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.runtime import sha
from scripts.research_fixed_findings import decide, parse_findings
from scripts.research_holistic import run, verify_replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    original = args.prior / args.task
    task_config = read(original / "config.json")
    runtime = read(original / "runtime.json")
    retained = read(args.prior / "task-results.json")[args.case]
    capture = read(original / "metrics.json")[args.case]
    if retained[args.task]["verified"] or not capture["scorable"]:
        raise ValueError("retry requires a complete response rejected by the finding validator")
    if task_config["model"] != "deepseek":
        raise ValueError("unknown research runtime")
    packets = {args.case: read(original / "packets.json")[args.case]}
    instruction = runtime["instruction"]
    verify_replay(original, packets, instruction=instruction)
    raw_path = original / f"{args.case}.response.json"
    try:
        parse_findings(read(raw_path)["choices"][0]["message"]["content"], packets[args.case])
    except ValueError:
        pass
    else:
        raise ValueError("original answer already parses; score it offline instead")

    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "retry-of.json", {"case": args.case, "task": args.task, "raw_sha256": sha(raw_path),
                                     "packets_sha256": digest(packets), "original": retained[args.task]})
    records = run(args.root, args.out / "capture", "deepseek", task_config["context_tokens"], packets,
                  instruction=instruction, reasoning_budget=task_config["reasoning_budget"],
                  completion_limit=task_config["completion_reserve"],
                  reasoning_effort=task_config.get("reasoning_effort"))
    if read(args.out / "capture/runtime.json")["model"] != runtime["model"]:
        raise ValueError("retry runtime identity differs from the original")
    result = {"verified": records[args.case]["scorable"], "findings": [],
              "call_seconds": records[args.case].get("wall_seconds", 0)}
    if result["verified"]:
        response = read(args.out / "capture" / raw_path.name)["choices"][0]["message"]["content"]
        try:
            result["findings"] = parse_findings(response, packets[args.case])
        except ValueError as error:
            result.update(verified=False, error=str(error))
    else:
        result["error"] = records[args.case]["status"]
    save(args.out / "summary.json", {"case": args.case, "task": args.task, "retry": result,
                                     "combined_disposition": decide([*(
                                         row for name, row in retained.items() if name != args.task), result])})


if __name__ == "__main__":
    main()
