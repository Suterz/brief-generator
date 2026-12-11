"""Compare verbatim claim anchoring inside the explanation task against the matched baseline."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from briefgen.reviewer_v8 import sections_for
from scripts.research_openai_baseline import reserve_and_run
from scripts.research_openai_r1 import final_text
from scripts.research_task_architecture import build, joined, parse_task
from scripts.research_task_batches import batch


ANCHOR = (
    "\n\nFor every proposed MATERIAL line, first give TARGET|claim ID|the exact entire sentence "
    "from that claim in the brief; do not drop introductory condition phrases, qualifiers or "
    "contrast clauses. This line has the same case-ID prefix as the existing CHECK and MATERIAL lines. "
    "In the MATERIAL reason explain why the stated result fails at the literal scope of the TARGET. "
    "If it is conditional, use a counterexample in which the condition is actually satisfied, "
    "or identify a different missing premise that can change the result even under that condition. "
    "A counterexample that requires violating a stated condition does not make a valid conditional "
    "incorrect. A more explicit answer to a different, unconditional question is optional. "
    "Do not include TARGET lines for CLEAR or WITHHOLD."
)


def exact_claims(packet):
    return {f"{section['location']}[{index}]": sentence
            for section in sections_for({"content": packet["complete_brief"]})
            for index, sentence in enumerate(section["sentences"])}


def strip_targets(text, packet):
    claims = exact_claims(packet)
    anchors, rows, verdicts = {}, [], set()
    for line in text.strip().splitlines():
        if line.startswith("TARGET|"):
            _, loc, quote = line.split("|", 2)
            if loc in anchors or claims.get(loc) != quote.strip():
                raise ValueError("TARGET must quote the entire exact bound claim once")
            anchors[loc] = quote.strip()
        else:
            rows.append(line)
            if line.startswith("MATERIAL|"):
                _, loc, _ = line.split("|", 2)
                if loc not in anchors:
                    raise ValueError("MATERIAL must follow an exact TARGET")
                verdicts.add(loc)
    if set(anchors) != verdicts:
        raise ValueError("a TARGET had no material verdict")
    return "\n".join(rows), anchors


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
