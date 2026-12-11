"""Test independent short obligations in a single verified native-reasoning call."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_decomposed_reviewer import check_witnesses, checked_findings
from scripts.research_fixed_findings import decide
from scripts.research_openai_baseline import INSTRUCTION, reserve_and_run
from scripts.research_openai_r1 import final_text, payload_for


PAIRS = (("dev-01", "dev-08"), ("dev-05", "dev-06"))
TASK = (
    "This call contains two independent briefs and unresolved review responsibilities for each. "
    "Each case has its own objective, complete brief, premises, excerpts and citations. Evaluate "
    "each independently, without transferring facts, sources or interpretations between cases. "
    "For each assigned role, preserve its output contract: two CHECK lines and its verdict. "
    "Prefix every line with the case ID and role followed by |, then the original line. "
    "E.g. case-id|role-id|CHECK|.... Do not give a joint verdict or roll up the cases."
)


def build(prior):
    requests, results, key = (read(prior / f"{name}.json")
                              for name in ("requests", "task-results", "grading-key"))
    captures = read(prior / "summary.json")["captures"]
    counts = read(prior / "reservation.json")["counted"]
    policy, boundary, _ = INSTRUCTION.partition("\n\nStart the final answer")
    if not boundary:
        raise ValueError("the holistic verdict-format boundary changed")
    jobs, inventory = {}, {}
    for index, pair in enumerate(PAIRS, 1):
        if len({key[case]["subject"] for case in pair}) != 2:
            raise ValueError("paired closure must not include matched variants")
        label = f"closure-{index}"
        messages = [{"role": "system", "content": policy + "\n\n" + TASK}]
        inventory[label] = {}
        for case in pair:
            selected = {}
            for role, task in results[case]["tasks"].items():
                request_id = f"{case}.{role}"
                capture = captures[request_id]
                usage = capture.get("usage") or {}
                if (not task["verified"] and capture["status"] == "completed"
                        and usage.get("input_tokens") == counts[request_id]
                        and usage.get("output_tokens_details", {}).get("reasoning_tokens") == 0):
                    selected[role] = requests[request_id]["input"]
            packet, = {request[1]["content"] for request in selected.values()}
            roles = {role: request[0]["content"] for role, request in selected.items()}
            messages.extend([{"role": "user", "content": f"Case {case}; assigned roles:\n" + json.dumps(roles)},
                             {"role": "user", "content": packet}])
            inventory[label][case] = {"roles": list(roles), "packet": json.loads(packet)}
        jobs[label] = payload_for(messages, 6144)
    if sum(len(spec["roles"]) for pair in inventory.values() for spec in pair.values()) != 6:
        raise ValueError("paired closure does not match the six preidentified zero-reasoning calls")
    return jobs, key, inventory, results


def collect(out, inventory, results):
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    audit = {}
    for label, pair in inventory.items():
        capture = captures[label]
        row = {"protocol_verified": False, "status": capture["status"]}
        audit[label] = row
        if not capture["scorable"] or capture["usage"]["input_tokens"] != counts[label]:
            continue
        scoped = {(case, role): [] for case, spec in pair.items() for role in spec["roles"]}
        try:
            for line in final_text(read(out / f"{label}.response.json")).strip().splitlines():
                case, role, text = line.split("|", 2)
                scoped[(case, role)].append(text)
            updates = {}
            for (case, role), lines in scoped.items():
                packet = pair[case]["packet"]
                verdict, checks = check_witnesses("\n".join(lines), packet)
                updates[(case, role)] = {**checked_findings(verdict, packet, role, role_contract=True),
                                         "evidence_checks": checks, "paired_closure": label}
        except (ValueError, KeyError) as error:
            row["protocol_error"] = str(error)
        else:
            for (case, role), update in updates.items():
                results[case]["tasks"][role] = update
                results[case]["disposition"] = decide(results[case]["tasks"].values())
            row["protocol_verified"] = True
    save(out / "closure-results.json", audit)
    save(out / "task-results.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, key, inventory, results = build(args.prior)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", key)
    save(args.out / "closure-plan.json", {label: {case: spec["roles"] for case, spec in pair.items()}
                                         for label, pair in inventory.items()})
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.out, inventory, results)


if __name__ == "__main__":
    main()
