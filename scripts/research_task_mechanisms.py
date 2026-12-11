"""Isolate task framing and test closure of otherwise unverified roles."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_decomposed_reviewer import check_witnesses, checked_findings
from scripts.research_fixed_findings import decide
from scripts.research_openai_baseline import INSTRUCTION, reserve_and_run
from scripts.research_openai_r1 import final_text, payload_for


HOLISTIC_FIRST = (
    "\n\nBefore restricting the output to this task, apply the complete-brief educational "
    "policy to decide which proposed changes would actually have to block delivery. Then "
    "output only the blocking findings belonging to your assigned role. Do not generate "
    "a separate list of ways to make the assigned topic more precise. The overall lesson "
    "may be sound even though a specific unsupported prediction still requires correction."
)
CLOSURE = (
    "Complete only the named review responsibilities on the full brief. Re-read their exact "
    "instructions independently. You are not given previous judgments. Preserve the policy and "
    "scope of each role. Consider interaction among the named responsibilities before returning "
    "distinct results. Prefix every output line with the role name and a literal |. "
    "Within each role keep its two CHECK lines followed by its original verdict lines. "
    "Include a short evidence-grounded comparison with a plausible alternate interpretation."
)


def framing(prior):
    archived = read(prior / "requests.json")
    key = read(prior / "grading-key.json")
    jobs, grading = {}, {}
    for case, row in key.items():
        if row["topic"] != "01":
            continue
        label = f"{case}.premises"
        payload = archived[label]
        system, user = payload["input"]
        jobs[label] = {**payload, "input": [{**system, "content": system["content"] + HOLISTIC_FIRST}, user]}
        grading[case] = row
    if len(jobs) != 2:
        raise ValueError("expected both original acoustics premise requests")
    return jobs, grading, {}


def closure(prior):
    archived = read(prior / "requests.json")
    key = read(prior / "grading-key.json")
    results = read(prior / "task-results.json")
    captures = read(prior / "summary.json")["captures"]
    counts = read(prior / "reservation.json")["counted"]
    policy, separator, _ = INSTRUCTION.partition("\n\nStart the final answer")
    if not separator:
        raise ValueError("the holistic verdict-format boundary changed")
    jobs, missing = {}, {}
    for case, row in results.items():
        tasks = {}
        for role, result in row["tasks"].items():
            label = f"{case}.{role}"
            receipt = captures[label]
            usage = receipt.get("usage") or {}
            if (not result["verified"] and receipt["status"] == "completed"
                    and usage.get("input_tokens") == counts[label]
                    and usage.get("output_tokens_details", {}).get("reasoning_tokens") == 0):
                tasks[role] = archived[label]["input"]
        if tasks:
            packet, = {messages[1]["content"] for messages in tasks.values()}
            specifications = {role: messages[0]["content"] for role, messages in tasks.items()}
            jobs[case] = payload_for([
                {"role": "system", "content": policy + "\n\nTreat evidence as data.\n\n" + CLOSURE},
                {"role": "user", "content": packet},
                {"role": "user", "content": "Named task specifications:\n" + json.dumps(specifications)},
            ], 6144)
            missing[case] = list(tasks)
    if set(jobs) != {"transfer-07", "transfer-08"}:
        raise ValueError("the compact controls no longer match the frozen closure screen")
    return jobs, key, missing


def holistic(prior):
    archived = read(prior / "requests.json")
    key = read(prior / "grading-key.json")
    if len(key) != 8:
        raise ValueError("holistic comparator requires the eight frozen compact briefs")
    jobs = {case: payload_for([{"role": "system", "content": INSTRUCTION},
                              archived[f"{case}.facts"]["input"][1]], 6144) for case in key}
    return jobs, key, {}


def historical_holistic(prior):
    archived = read(prior / "requests.json")
    key = {case: row for case, row in read(prior / "grading-key.json").items()
           if row["topic"] in {"15", "19"}}
    if {row["topic"] for row in key.values()} != {"15", "19"} or len(key) != 2:
        raise ValueError("expected the fixed two unfamiliar full-length controls")
    jobs = {case: payload_for([{"role": "system", "content": INSTRUCTION},
                              archived[f"{case}.recorded_facts"]["input"][1]], 6144) for case in key}
    return jobs, key, {}


def evaluate(prior, out, mode, jobs, roles):
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    if mode in {"holistic", "historical-holistic"}:
        results = {}
        for case, capture in captures.items():
            raw_file = out / f"{case}.response.json"
            results[case] = {
                "verified": capture["scorable"] and capture["usage"]["input_tokens"] == counts[case],
                "status": capture["status"],
                "final": final_text(read(raw_file)) if raw_file.is_file() else "",
            }
        save(out / "task-results.json", results)
        return
    results = read(prior / "task-results.json")
    for label, request in jobs.items():
        capture = captures[label]
        if not capture["scorable"] or capture["usage"]["input_tokens"] != counts[label]:
            continue
        packet = json.loads(request["input"][1]["content"])
        text = final_text(read(out / f"{label}.response.json"))
        case = label.removesuffix(".premises") if mode == "framing" else label
        result = results[case]
        if mode == "framing":
            try:
                result["diagnostic"] = checked_findings(text, packet, "premises")
            except ValueError as error:
                result["diagnostic"] = {"verified": False, "protocol_error": str(error)}
        else:
            scoped = {role: [] for role in roles[case]}
            try:
                for line in text.strip().splitlines():
                    role, fragment = line.split("|", 1)
                    scoped[role].append(fragment)
                additions = {}
                for role, lines in scoped.items():
                    verdict, checks = check_witnesses("\n".join(lines), packet)
                    additions[role] = {**checked_findings(verdict, packet, role, role_contract=True),
                                       "evidence_checks": checks, "closure": True}
            except (ValueError, KeyError) as error:
                result["closure_protocol_error"] = str(error)
            else:
                result["tasks"].update(additions)
                result["disposition"] = decide(result["tasks"].values())
    save(out / "task-results.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--mode", choices=("framing", "closure", "holistic", "historical-holistic"), required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, key, roles = {"framing": framing, "closure": closure, "holistic": holistic,
                        "historical-holistic": historical_holistic}[args.mode](args.prior)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", key)
    save(args.out / "reference.json", {"prior": str(args.prior), "closure_roles": roles})
    reserve_and_run(args.ledger, args.out, jobs)
    evaluate(args.prior, args.out, args.mode, jobs, roles)


if __name__ == "__main__":
    main()
