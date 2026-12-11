"""Compare verbatim claim anchoring inside the explanation task against the matched baseline."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_openai_baseline import reserve_and_run
from scripts.research_openai_r1 import final_text
from scripts.research_task_architecture import build, joined, parse_task
from scripts.research_task_anchors import ANCHOR, strip_targets
from scripts.research_task_batches import batch


def prepare(compact, prior):
    single, key, inventory = build(None, None, compact, "compact", None, candidate=True)
    old_requests, assignment = batch(single, key, inventory)
    prior_requests = read(prior / "requests.json")
    if read(prior / "grading-key.json") != key:
        raise ValueError("the benchmark inventory changed")
    jobs = {}
    for label, request in old_requests.items():
        if assignment[label]["role"] != "explanations":
            continue
        if request != prior_requests[label]:
            raise ValueError("baseline explanation batch changed")
        instruction, *users = request["input"]
        jobs[label] = {**request, "input": [{**instruction, "content": instruction["content"] + ANCHOR}, *users]}
    return jobs, {label: assignment[label] for label in jobs}, key, single


def collect(prior, out, assignment, single):
    tasks = read(prior / "task-results.json")
    counts = read(out / "reservation.json")["counted"]
    for label, capture in read(out / "summary.json")["captures"].items():
        group = assignment[label]
        role = group["role"]
        outputs = {case: [] for case in group["cases"]}
        for case in outputs:
            tasks[case]["tasks"][role] = {"verified": False, "status": capture["status"], "findings": []}
        if not capture["scorable"] or capture["usage"]["input_tokens"] != counts[label]:
            continue
        try:
            for line in final_text(read(out / f"{label}.response.json")).strip().splitlines():
                case, joined_text = line.split("|", 1)
                outputs[case].append(joined_text)
        except (ValueError, KeyError) as error:
            for case in outputs:
                tasks[case]["tasks"][role]["protocol_error"] = str(error)
            continue
        for case, lines in outputs.items():
            row = tasks[case]["tasks"][role]
            packet = json.loads(single[f"{case}.{role}"]["input"][1]["content"])
            try:
                text, anchors = strip_targets("\n".join(lines), packet)
                row.update(parse_task(text, packet, role, candidate=True, presentation_quotes=True),
                           exact_targets=anchors)
            except (ValueError, KeyError) as error:
                row["protocol_error"] = str(error)
    save(out / "task-results.json", {case: joined(row["tasks"]) for case, row in tasks.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("compact", "prior", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, assignment, key, single = prepare(args.compact, args.prior)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "assignment.json", assignment)
    save(args.out / "grading-key.json", key)
    save(args.out / "prior.json", {"reused_roles": str(args.prior / "task-results.json")})
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.prior, args.out, assignment, single)


if __name__ == "__main__":
    main()
