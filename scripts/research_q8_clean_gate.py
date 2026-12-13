"""Run the frozen, adapted 20-case Q8 gate without reusing answers or retrying cases."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import (
    COMPLETION, CONTEXT, REASONING, checked_reference, compact, historical, task_row,
)
from scripts.research_q8_task_boundary import ELIGIBLE
from scripts.research_q8_task_followup import (
    FRESH_HASHES, RESULT_PROOF, RESULT_PROOF_CONDITIONAL, adapt_fresh, adjusted,
    parse_application, parse_explanation,
)


def target_locations(packet):
    return sorted(loc for loc in packet["citation_map"] if not loc.startswith(("example/", "transfer/")))


def adapted_messages(role, messages, *, batched, conditional_contrast=False):
    if role == "applications" and conditional_contrast:
        prefix = "\nIn a batch prefix each RESULT line with its case ID." if batched else ""
        return adjusted(messages, RESULT_PROOF_CONDITIONAL + prefix)
    if batched:
        messages = adapt_fresh(role, messages)
    elif role == "applications":
        messages = adjusted(messages, RESULT_PROOF)
    if role == "explanations":
        if batched:
            targets = {messages[i]["content"].removeprefix("Case ID: "):
                       target_locations(json.loads(messages[i + 1]["content"]))
                       for i in range(1, len(messages), 2)}
        else:
            targets = {"this brief": target_locations(json.loads(messages[1]["content"]))}
        messages = adjusted(messages, ELIGIBLE + json.dumps(targets))
    return messages


def parse(role, status, text, packet, *, batched, conditional_contrast=False):
    if role == "applications":
        return parse_application(role, status, text, packet, allow_transfer=True,
                                 conditional_contrast=conditional_contrast)
    if role == "explanations":
        return parse_explanation(status, text, packet, anchored=batched, retain_overlaps=True)
    return task_row(role, status, text, packet, presentation=True)


def repair_targets(results):
    """Group a proposed edit once per target without selecting between ungraded wordings."""
    output = {}
    for case, row in results.items():
        targets = {}
        if row["disposition"] not in {"material_correction", "citation_repair"}:
            continue
        for role, task in row["tasks"].items():
            if not task["verified"]:
                continue
            for item in task["findings"]:
                locator = item.get("location")
                if locator is None:
                    continue
                group = targets.setdefault(locator, {"binding_additions": [], "replacement_options": []})
                if item["kind"] == "citation_repair":
                    if item["source"] not in group["binding_additions"]:
                        group["binding_additions"].append(item["source"])
                elif item["kind"] == "material_correction":
                    replacements = group["replacement_options"]
                    existing = next((r for r in replacements if r["text"] == item["replacement"]), None)
                    if existing is None:
                        replacements.append({"text": item["replacement"], "roles": [role]})
                    elif role not in existing["roles"]:
                        existing["roles"].append(role)
        output[case] = targets
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "fresh", "out"):
        cli.add_argument(f"--{name}", type=Path, required=True)
    cli.add_argument("--conditional-result-contract", action="store_true")
    args = cli.parse_args()
    frozen = read(args.reference)
    if (frozen["status"], frozen["target"]) != ("bounded-task-reference", "deepseek-q8"):
        raise ValueError("expected the frozen Astra task reference")
    inputs = {suite: checked_reference(args.root, frozen, suite) for suite in ("history", "compact")}
    inputs["fresh"] = [read(args.fresh / f"{name}.json") for name in ("requests", "grading-key", "assignment")]
    if tuple(digest(value) for value in inputs["fresh"]) != FRESH_HASHES:
        raise ValueError("the new eight-case transfer inventory changed")
    if [len(values[1]) for values in inputs.values()] != [4, 8, 8]:
        raise ValueError("expected the fixed 20-case panel")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "config.json", {"reference": frozen, "fresh_hashes": FRESH_HASHES,
                                   "context": CONTEXT, "reasoning": REASONING, "completion": COMPLETION,
                                   "temperature": 1.0, "seed": 437, "task_retries": 0,
                                   "conditional_result_contract": args.conditional_result_contract,
                                   "batch_records": "case-first or validated record-type-first"})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        for suite, values in inputs.items():
            batched = suite != "history"
            adapter = lambda role, messages: adapted_messages(
                role, messages, batched=batched, conditional_contrast=args.conditional_result_contract)
            parser = lambda role, status, text, packet: parse(
                role, status, text, packet, batched=batched, conditional_contrast=args.conditional_result_contract)
            directory = args.out / suite
            if batched:
                compact(call, directory, *values, adapter=adapter, parser=parser)
            else:
                historical(call, directory, *values, adapter=adapter, parser=parser, allow_closure=False)
            save(directory / "repair-targets.json", repair_targets(read(directory / "final-results.json")))


if __name__ == "__main__":
    main()
