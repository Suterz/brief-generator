"""Run the four-task Q8 reviewer with exactly one complete brief per request."""
import argparse
from functools import partial
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import ACTIVE_MANIFEST
from scripts.research_capacity import development_cases
from scripts.research_holistic import api, frozen_cases, host_memory, messages_for, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, checked_reference, historical, receipt, task_row
from scripts.research_openai_baseline import INSTRUCTION
from scripts.research_q8_clean_gate import adapted_messages, consolidate_repairs, repair_targets
from scripts.research_q8_final_contracts import COMPLETION, REASONING
from scripts.research_q8_task_followup import FRESH_HASHES, parse_application, parse_explanation
from scripts.research_task_anchors import ANCHOR
from scripts.research_task_architecture import SCOPES, instruction


REPO = Path(__file__).resolve().parents[1]
SINGLE_ANCHOR = ANCHOR.replace(
    " This line has the same case-ID prefix as the existing CHECK and MATERIAL lines.", "")
CONFIG = {
    "architecture": "single-brief four-task Q8",
    "native_reasoning": True, "require_nonzero_reasoning": False,
    "context": CONTEXT, "reasoning": REASONING, "completion": COMPLETION,
    "temperature": 1.0, "seed": 437, "task_retries": 0,
    "check_format": "scope contrast may be included in the basis field",
    "replacement_target": "single target bound by caller",
}


def unbatch(requests, key, assignment):
    packets = {}
    for label, slot in assignment.items():
        messages = requests[label]["input"]
        if len(messages) != 1 + 2 * len(slot["cases"]):
            raise ValueError("unexpected archived compact layout")
        for index, case in enumerate(slot["cases"]):
            marker, packet = messages[2 * index + 1:2 * index + 3]
            if marker["content"] != f"Case ID: {case}" or packet["role"] != "user":
                raise ValueError("archived full-packet assignment changed")
            if case in packets and packets[case] != packet:
                raise ValueError("archived responsibilities disagree about the full brief")
            packets[case] = packet
    if set(packets) != set(key):
        raise ValueError("archived packet inventory does not match the frozen key")
    return packets


def input_panels(args):
    if args.suite == "matched":
        reference = read(args.reference)
        hreq, hkey, _ = checked_reference(args.root, reference, "history")
        history = {case: hreq[f"{case}.recorded_facts"]["input"][1] for case in hkey}
        fresh = [read(args.fresh / f"{name}.json") for name in ("requests", "grading-key", "assignment")]
        if tuple(digest(value) for value in fresh) != FRESH_HASHES:
            raise ValueError("frozen fresh transfer inventory changed")
        compact = checked_reference(args.root, reference, "compact")
        return {"history": (history, hkey), "compact": (unbatch(*compact), compact[1]),
                "fresh": (unbatch(*fresh), fresh[1])}
    if args.suite == "development":
        commitment = read(REPO / "benchmarks/holistic-commitments.json")["development"]
        packets, key = development_cases(args.development, commitment)
        if len(key) != 40:
            raise ValueError("expected the forty original compact development cases")
    else:
        packets, key = frozen_cases(args.root, read(ACTIVE_MANIFEST), "all")
        if len(key) != 33:
            raise ValueError("expected the active 33-bundle historical inventory")
    return {args.suite: ({case: messages_for(packet, INSTRUCTION)[1] for case, packet in packets.items()}, key)}


def task_plan(packets):
    requests, assignment = {}, {}
    for case, message in packets.items():
        body = json.loads(message["content"])["complete_brief"]
        eligible = body["example"] is not None or body["transfer"] is not None
        assignment[case] = [role for role in SCOPES if role != "applications" or eligible]
        for role in assignment[case]:
            request = [{"role": "system", "content": instruction(role, candidate=True)}, message]
            request = adapted_messages(role, request, batched=False, conditional_contrast=True,
                                       consolidate=True, single_repair=True)
            if role == "explanations":
                request[0] = {**request[0], "content": request[0]["content"] + SINGLE_ANCHOR}
            if request[1:] != [message]:
                raise ValueError("primary task must have exactly one intact case packet")
            requests[f"{case}.{role}"] = {"input": request}
    return requests, assignment


def parse(role, status, text, packet):
    if role == "explanations":
        return parse_explanation(status, text, packet, anchored=True, retain_overlaps=True,
                                 combined_check_text=True)
    if role == "applications":
        return parse_application(role, status, text, packet, allow_transfer=True, conditional_contrast=True,
                                 combined_check_text=True)
    return task_row(role, status, text, packet, presentation=True, combined_check_text=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--suite", choices=("matched", "development", "historical"), required=True)
    for name in ("reference", "fresh", "development"):
        cli.add_argument(f"--{name}", type=Path)
    args = cli.parse_args()
    if (args.suite == "matched" and not (args.reference and args.fresh)
            or args.suite == "development" and not args.development):
        cli.error("supply the frozen reference receipts for the selected suite")
    panels = input_panels(args)
    inputs = {name: (*task_plan(packets), key) for name, (packets, key) in panels.items()}
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "config.json", {**CONFIG, "suite": args.suite,
                                   "request_sha256_by_panel": {name: digest(v[0]) for name, v in inputs.items()}})
    capture = partial(receipt, reasoning=REASONING, completion=COMPLETION, require_trace=False)
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        for name, (requests, assignment, key) in inputs.items():
            directory = args.out / name
            historical(call, directory, requests, key, assignment, parser=parse, allow_closure=False, capture=capture)
            results = read(directory / "final-results.json")
            targets = repair_targets(results)
            save(directory / "repair-targets.json", targets)
            consolidate_repairs(call, directory, results, targets, capture, batched=False, single_repair=True,
                                implicit_target=True)


if __name__ == "__main__":
    main()
