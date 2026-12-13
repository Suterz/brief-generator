"""Test conditional contrast requirements on the complete acoustic application pair."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, REASONING, final_text, receipt
from scripts.research_q8_task_followup import RESULT_PROOF_CONDITIONAL, adjusted, parse_application
from scripts.research_task_architecture import joined


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    key = read(args.prior / "grading-key.json")
    cases = [case for case, row in key.items() if row["topic"] == "01"]
    if len(cases) != 2:
        raise ValueError("expected both frozen acoustics variants")
    requests = read(args.prior / "requests.json")
    results = read(args.prior / "final-results.json")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", key)
    save(args.out / "study.json", {"prior": str(args.prior), "cases": cases, "role": "applications"})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        for case in cases:
            label = f"{case}.applications"
            messages = adjusted(requests[label]["input"], RESULT_PROOF_CONDITIONAL)
            status = receipt(call, label, messages)
            packet = json.loads(messages[1]["content"])
            text = final_text(args.out, label) if status["scorable"] else ""
            tasks = results[case]["tasks"]
            tasks["applications"] = parse_application("applications", status, text, packet,
                                                      allow_transfer=True, conditional_contrast=True)
            results[case] = joined(tasks)
        save(args.out / "task-results.json", results)


if __name__ == "__main__":
    main()
