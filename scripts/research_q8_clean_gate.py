"""Run the frozen, adapted 20-case Q8 gate without reusing answers or retrying cases."""
import argparse
from functools import partial
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import (
    COMPLETION, CONTEXT, REASONING, checked_reference, compact, final_text, historical, receipt, task_row,
)
from scripts.research_q8_task_boundary import ELIGIBLE
from scripts.research_q8_gate_diagnostics import DEFER, MERGE, replacement_results
from scripts.research_q8_final_contracts import (
    BINDING, IMPLICIT_TARGET_MERGE, SINGLE_MERGE, single_replacement_result,
)
from scripts.research_q8_task_followup import (
    FRESH_HASHES, RESULT_PROOF, RESULT_PROOF_CONDITIONAL, adapt_fresh, adjusted,
    parse_application, parse_explanation,
)
from scripts.research_task_anchors import exact_claims
from scripts.research_q8_json_repair import REPAIR_FORMAT, REPAIR_SCHEMA, parse_replacement


def target_locations(packet):
    return sorted(loc for loc in packet["citation_map"] if not loc.startswith(("example/", "transfer/")))


def adapted_messages(role, messages, *, batched, conditional_contrast=False, consolidate=False,
                     single_repair=False):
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
        suffix = DEFER if consolidate and not batched else ""
        messages = adjusted(messages, ELIGIBLE + json.dumps(targets) + suffix)
    if single_repair and role == "bindings" and not batched:
        packet = json.loads(messages[1]["content"])
        ids = ", ".join(source["id"] for source in packet["retained_excerpts"])
        messages = adjusted(messages, BINDING.format(ids=ids))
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


def sole_sentence_alias(locus, packet):
    section, marker, _ = locus.rpartition("[")
    if marker and [loc for loc in exact_claims(packet) if loc.startswith(section + "[")] == [locus]:
        return section
    return None


def consolidate_repairs(call, directory, results, targets, capture, *, batched, single_repair=False,
                        implicit_target=False, json_output=False):
    """Choose one grounded replacement only when a target has distinct alternatives."""
    pending = [(case, locus, item["replacement_options"])
               for case, rows in targets.items() for locus, item in rows.items()
               if len(item["replacement_options"]) > 1]
    selected = {}
    for case, rows in targets.items():
        selected[case] = {}
        for locus, item in rows.items():
            selected[case][locus] = {"binding_additions": item["binding_additions"]}
            if len(item["replacement_options"]) == 1:
                selected[case][locus]["replacement"] = item["replacement_options"][0]["text"]
    if pending:
        source = directory / "isolated-packets" if batched else directory
        requests = read(source / "requests.json")
        key = read(directory / "grading-key.json")
        out = directory / "repair-selection"
        out.mkdir()
        call.out = out
    batch_no = 0
    if json_output and (batched or not single_repair or not implicit_target):
        raise ValueError("JSON repair selection requires one implicit target per request")
    batch_size = 3 if batched and not single_repair else 1
    while pending:
        batch_no += 1
        selected_rows, held, subjects = [], [], set()
        for proposal in pending:
            case = proposal[0]
            subject = key[case].get("subject", key[case].get("topic", case))
            if subject in subjects or len(selected_rows) >= batch_size:
                held.append(proposal)
            else:
                selected_rows.append(proposal)
                subjects.add(subject)
        pending = held
        prompt = IMPLICIT_TARGET_MERGE if implicit_target else SINGLE_MERGE if single_repair else MERGE
        if json_output:
            prompt = MERGE.partition("Return CASE|")[0] + REPAIR_FORMAT
        messages = [{"role": "system", "content": prompt}]
        inventory = {}
        aliases = {}
        for case, locus, options in selected_rows:
            packet = next(row["input"][1] for label, row in requests.items() if label.startswith(case + "."))
            if single_repair:
                messages.extend([packet, {"role": "user", "content":
                                           f"Edit target {locus}\n" + json.dumps(options)}])
                if implicit_target:
                    aliases[case] = sole_sentence_alias(locus, json.loads(packet["content"]))
            else:
                messages.extend([{"role": "user", "content": f"CASE {case}; edit target {locus}"}, packet,
                                 {"role": "user", "content": json.dumps(options, ensure_ascii=False)}])
            inventory[case] = locus
        label = f"selection-{batch_no:02}"
        status = capture(call, label, messages, schema=REPAIR_SCHEMA) if json_output else capture(call, label, messages)
        text = final_text(out, label) if status["scorable"] else ""
        if single_repair:
            (case, locus), = inventory.items()
            report = (parse_replacement(text, status, case, locus) if json_output else
                      single_replacement_result(text, status, case, locus, implicit_target=implicit_target,
                                                section_alias=aliases.get(case)))
        else:
            report = replacement_results(text, status, inventory)
        save(out / f"{label}.selection.json", report)
        for case, locus in inventory.items():
            proposal = report.get("proposals", {}).get(case, {})
            selected[case][locus].update(proposal)
            if "replacement" not in proposal:
                results[case]["disposition"] = ("withhold" if "withhold" in proposal else "incomplete")
    save(directory / "consolidated-repairs.json", selected)
    save(directory / "gate-final-results.json", results)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "fresh", "out"):
        cli.add_argument(f"--{name}", type=Path, required=True)
    cli.add_argument("--conditional-result-contract", action="store_true")
    cli.add_argument("--resolve-repair-options", action="store_true")
    cli.add_argument("--single-repair", action="store_true",
                     help="use the tested individual repair and historical binding contracts")
    args = cli.parse_args()
    if args.single_repair and not args.resolve_repair_options:
        cli.error("--single-repair also requires --resolve-repair-options")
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
    reasoning, completion = (12000, 13800) if args.resolve_repair_options else (REASONING, COMPLETION)
    capture = partial(receipt, reasoning=reasoning, completion=completion)
    save(args.out / "config.json", {"reference": frozen, "fresh_hashes": FRESH_HASHES,
                                   "context": CONTEXT, "reasoning": reasoning, "completion": completion,
                                   "temperature": 1.0, "seed": 437, "task_retries": 0,
                                   "conditional_result_contract": args.conditional_result_contract,
                                   "batch_records": "case-first or validated record-type-first",
                                   "resolve_distinct_replacements": args.resolve_repair_options,
                                   "single_repair_contract": args.single_repair})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=reasoning,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        for suite, values in inputs.items():
            batched = suite != "history"
            adapter = lambda role, messages: adapted_messages(
                role, messages, batched=batched, conditional_contrast=args.conditional_result_contract,
                consolidate=args.resolve_repair_options, single_repair=args.single_repair)
            parser = lambda role, status, text, packet: parse(
                role, status, text, packet, batched=batched, conditional_contrast=args.conditional_result_contract)
            directory = args.out / suite
            if batched:
                compact(call, directory, *values, adapter=adapter, parser=parser, capture=capture)
            else:
                historical(call, directory, *values, adapter=adapter, parser=parser, allow_closure=False,
                           capture=capture)
            results = read(directory / "final-results.json")
            targets = repair_targets(results)
            save(directory / "repair-targets.json", targets)
            if args.resolve_repair_options:
                consolidate_repairs(call, directory, results, targets, capture, batched=batched,
                                    single_repair=args.single_repair)


if __name__ == "__main__":
    main()
