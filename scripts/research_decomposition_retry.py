"""Bounded telemetry-only fallback for zero-reasoning task completions."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_decomposed_reviewer import TASKS, WITNESS_PROTOCOL, check_witnesses, checked_findings
from scripts.research_fixed_findings import decide
from scripts.research_openai_baseline import reserve_and_run
from scripts.research_openai_r1 import final_text


FALLBACK = (
    "\n\nBefore choosing the same two CHECK lines and the verdict, compare the most plausible "
    "alternative reading of the decisive claim against the authorized evidence. For CLEAR, identify "
    "what specifically rules out a mistaken attribution, an unsupported inference or a missing "
    "binding within this task. For a finding, explain what the competing readings predict or "
    "require, and what distinguishes them. Keep the checks concise and do not assume that an "
    "alternative is valid merely because it can be imagined."
)


def eligible(prior):
    if (prior / "prior.json").exists():
        raise ValueError("fallback is limited to one stage")
    requests, result, summary = (read(prior / f"{name}.json")
                                 for name in ("requests", "task-results", "summary"))
    counts = read(prior / "reservation.json")["counted"]
    jobs = {}
    for label, payload in requests.items():
        case, task = label.rsplit(".", 1)
        capture = summary["captures"][label]
        usage = capture.get("usage") or {}
        if (task in TASKS and not result[case]["tasks"][task]["verified"]
                and capture["status"] == "completed" and usage.get("input_tokens") == counts[label]
                and usage.get("output_tokens_details", {}).get("reasoning_tokens") == 0):
            system, user = payload["input"]
            if WITNESS_PROTOCOL not in system["content"]:
                raise ValueError("fallback requires the exact evidence-check contract")
            jobs[label] = {**payload, "input": [{**system, "content": system["content"] + FALLBACK}, user]}
    return jobs


def apply_receipts(prior, out, jobs):
    old = read(prior / "task-results.json")
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    for label, payload in jobs.items():
        case, task = label.rsplit(".", 1)
        capture = captures[label]
        row = {"verified": False, "findings": [], "status": capture["status"], "fallback": True}
        if capture["scorable"] and capture["usage"]["input_tokens"] == counts[label]:
            packet = json.loads(payload["input"][1]["content"])
            try:
                text, witnesses = check_witnesses(final_text(read(out / f"{label}.response.json")), packet)
                row.update(checked_findings(text, packet, task, role_contract=True), evidence_checks=witnesses)
            except ValueError as error:
                row["protocol_error"] = str(error)
        if old[case]["tasks"][task]["verified"]:
            raise ValueError("fallback attempted to replace a verified task")
        old[case]["tasks"][task] = row
        old[case]["disposition"] = decide(old[case]["tasks"].values())
    save(out / "task-results.json", old)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs = eligible(args.prior)
    if not jobs:
        print("No telemetry-only fallback eligible.")
        return
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", read(args.prior / "grading-key.json"))
    save(args.out / "prior.json", {"task_results": str(args.prior / "task-results.json"),
                                  "trigger": "completed response reported exactly zero reasoning tokens"})
    reserve_and_run(args.ledger, args.out, jobs)
    apply_receipts(args.prior, args.out, jobs)


if __name__ == "__main__":
    main()
