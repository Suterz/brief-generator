"""Test explicit target ownership on the one compact explanation batch that crossed it."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, REASONING, final_text, receipt
from scripts.research_q8_task_followup import adjusted, parse_explanation
from scripts.research_task_architecture import joined


LABEL = "explanations-batch-2"
ELIGIBLE = (
    "\n\nYour proposed TARGET and MATERIAL lines must name an eligible location in the list for that case. "
    "Example and transfer locations belong to the application task even when you notice a genuine error there. "
    "Use them only as context; do not propose a material edit for one, do not move the same edit to an unrelated "
    "location, and return CLEAR if the locations you own have no material inference error. "
    "The following allowlist restricts actions, not the brief, assumptions or evidence you consider:\n"
)


def prepare(prior):
    requests = read(prior / "requests.json")
    recorded = read(prior / f"{LABEL}.input.json")["request"]["messages"]
    if recorded[1:] != requests[LABEL]["input"][1:]:
        raise ValueError("archived compact case messages changed")
    packets = {}
    for index in range(1, len(recorded), 2):
        case = recorded[index]["content"].removeprefix("Case ID: ")
        packets[case] = json.loads(recorded[index + 1]["content"])
    locations = {case: sorted(loc for loc in packet["citation_map"]
                              if not loc.startswith(("example/", "transfer/")))
                 for case, packet in packets.items()}
    return adjusted(recorded, ELIGIBLE + json.dumps(locations)), packets


def collect(out, prior, status, packets):
    results = read(prior / "task-results.json")
    groups = {case: [] for case in packets}
    try:
        if status["scorable"]:
            for line in final_text(out, LABEL).splitlines():
                if line.strip():
                    case, text = line.split("|", 1)
                    groups[case].append(text)
    except (ValueError, KeyError) as error:
        status = {**status, "scorable": False, "protocol_error": str(error)}
    for case, lines in groups.items():
        rows = results[case]["tasks"]
        row = parse_explanation(status, "\n".join(lines), packets[case])
        if "protocol_error" in status:
            row["protocol_error"] = status["protocol_error"]
        rows["explanations"] = row
        results[case] = joined(rows)
    save(out / "task-results.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    messages, packets = prepare(args.prior)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "grading-key.json", read(args.prior / "grading-key.json"))
    save(args.out / "study.json", {"prior": str(args.prior), "batch": LABEL})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        collect(args.out, args.prior, receipt(call, LABEL, messages), packets)


if __name__ == "__main__":
    main()
