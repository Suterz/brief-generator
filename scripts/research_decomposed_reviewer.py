"""Budgeted task-based Astra research with deterministic disposition assembly."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_fixed_findings import OUTPUT, decide, parse_findings
from scripts.research_holistic import messages_for
from scripts.research_local_reference_replay import matched_cases
from scripts.research_openai_baseline import INSTRUCTION, reserve_and_run
from scripts.research_openai_r1 import final_text, payload_for
from scripts.research_premise_transfer import KEY_SHA, PACKETS_SHA


TASKS = {
    "facts": (
        "Find material factual errors in definitions, observations, measurements, quantities and their "
        "attribution to a subject, group or study. Check whether the brief claims that something was "
        "observed as opposed to offering an illustrative application. Use the complete brief to decide "
        "its actual scope. A reasonable application of the supported mechanism does not need an example "
        "with identical wording in the source. Do not review explanatory entailment, hypothetical "
        "predictions or citation bookkeeping in this role."
    ),
    "premises": (
        "Check explanatory inferences, generalizations and predictions, including in worked examples, "
        "transfers and conclusions. Start at the actual claimed result, rather than an easier neighboring "
        "or more general claim. Determine which premises and inputs fix it and whether they are supplied "
        "anywhere in the complete brief or its scoped evidence. Look for a counterexample that respects "
        "all stated conditions. A hypothetical framing is not itself a premise. Evaluate conditional "
        "claims under their conditions. Repair only the missing or wrong reasoning, using a sufficient "
        "conditional or the correct general relation; do not replace a sufficient condition with a "
        "claim of necessity. Do not review observation attribution or citation bookkeeping in this role."
    ),
    "bindings": (
        "Check source authorization at the exact claim locations, including independently asserted "
        "prose claims. An accurate paraphrase, combination of authorized sources or reasonable "
        "illustrative inference does not require verbatim source wording. For citation-only repair, "
        "name every affected location that independently asserts the same unsupported clause, including "
        "prose linked to facts, without adding a binding where authority is already established. Issue "
        "one CITATION line per location and source with the exact source witness. Do not order a wording "
        "change. If important support cannot be established and no retained source resolves the issue, "
        "withhold with the exact claim and gap. Do not withhold merely because a claim may have a material "
        "problem being checked by another task."
    ),
}
OUTPUT_LIMIT = 6144
OPERATING_SCOPE = (
    "A controlled illustration may use a standard operating convention supported by its context or "
    "authorized source (for example, reading a quantity using an instrument that measures that quantity). "
    "Do not turn the illustration into a guarantee about arbitrary implementations, failures or out-of-scope "
    "conditions. Before blocking it with a counterexample, show that it stays within the claim's actual "
    "operating scope and changes the specific taught outcome. An unfixed input of the stated relationship "
    "that changes that outcome remains a required correction."
)
DEVELOPMENT_HASHES = (
    "0a71494abef5858985d2334dde59945f17aed841cd8bf7b689229380de2f4fd1",
    "6337a81a3adb06cdc6d91ce8fe1cdb3fc8efcd453a7631f23aaee8dea1fca111",
)


def instruction_for(task, guarded=False):
    scope = "\n\n" + OPERATING_SCOPE if guarded and task == "premises" else ""
    return (
        INSTRUCTION
        + "\n\nPerform only this assigned responsibility. The policy above still applies to every decision. "
        "The scoped output format below replaces the whole-brief verdict format.\n\n"
        + TASKS[task] + scope + "\n\n" + OUTPUT
    )


def panel(reference, decision, compact, split, development=None, *, guarded=False):
    if split in {"historical", "premise-repeat"}:
        instruction, packets, key = matched_cases(reference, read(decision))
        if instruction != INSTRUCTION:
            raise ValueError("historical control differs from the frozen holistic instruction")
    else:
        directory, hashes = (compact, (PACKETS_SHA, KEY_SHA)) if split == "compact" else (
            development, DEVELOPMENT_HASHES)
        packets, key = (read(directory / f"{name}.json") for name in ("packets", "key"))
        if (digest(packets), digest(key)) != hashes or set(packets) != set(key):
            raise ValueError("development inventory differs from the frozen panel")
    requests = {}
    if split == "premise-repeat":
        key = {label: row for label, row in key.items() if row["topic"] == "01"}
        packets = {label: packets[label] for label in key}
    for label, packet in packets.items():
        for task in ("premises",) if split == "premise-repeat" else TASKS:
            request_id = f"{label}.{task}"
            requests[request_id] = payload_for(messages_for(packet, instruction_for(task, guarded)), OUTPUT_LIMIT)
    return requests, key


def aggregate(out, task_names=TASKS):
    requests, summary, key = (read(out / f"{name}.json")
                              for name in ("requests", "summary", "grading-key"))
    counts = read(out / "reservation.json")["counted"]
    captures = summary["captures"]
    expected = {f"{label}.{task}" for label in key for task in task_names}
    if set(requests) != expected or set(captures) != expected or set(counts) != expected:
        raise ValueError("incomplete task inventory")
    results = {}
    for label in key:
        rows = {}
        for task in task_names:
            case = f"{label}.{task}"
            capture = captures[case]
            row = {"verified": False, "status": capture["status"], "findings": []}
            if capture["scorable"] and capture["usage"]["input_tokens"] == counts[case]:
                packet = json.loads(requests[case]["input"][1]["content"])
                raw = read(out / f"{case}.response.json")
                try:
                    findings = parse_findings(final_text(raw), packet)
                    permitted = {"withhold", "citation_repair" if task == "bindings" else "material_correction"}
                    if any(item["kind"] not in permitted for item in findings):
                        raise ValueError("finding falls outside the assigned responsibility")
                except ValueError as error:
                    row["protocol_error"] = str(error)
                else:
                    row.update(verified=True, findings=findings)
            rows[task] = row
        results[label] = {"disposition": decide(rows.values()), "tasks": rows}
    save(out / "task-results.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "decision", "compact", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--development", type=Path)
    parser.add_argument("--split", choices=("historical", "compact", "development", "premise-repeat"), required=True)
    parser.add_argument("--guarded-premises", action="store_true")
    args = parser.parse_args()
    if args.split == "development" and args.development is None:
        parser.error("--development is required for the development split")
    os.umask(0o077)
    requests, key = panel(args.reference, args.decision, args.compact, args.split, args.development,
                          guarded=args.guarded_premises)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", requests)
    save(args.out / "grading-key.json", key)
    reserve_and_run(args.ledger, args.out, requests)
    aggregate(args.out, ("premises",) if args.split == "premise-repeat" else TASKS)


if __name__ == "__main__":
    main()
