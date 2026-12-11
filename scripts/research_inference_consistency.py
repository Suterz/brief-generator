"""Test whether a final material objection preserves its own interpretation of the brief."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_openai_baseline import INSTRUCTION, reserve_and_run
from scripts.research_openai_r1 import final_text, payload_for
from scripts.research_passage_objections import classify


CHECK = (
    "Read each complete brief independently. For each proposed material finding, identify the exact "
    "claim as stated, including any explicit conditions in its sentence or applicable premises in "
    "the surrounding brief. The two prior evidence checks are hypotheses, not verdicts. Do not "
    "turn a conditional into a report that its condition holds. A counterexample to a conditional "
    "must satisfy that condition. A condition may be sufficient without being necessary. If the "
    "finding would teach the same correct conclusion more explicitly, dismiss it. If the actual "
    "condition is insufficient or the stated outcome is false even under it, keep the finding. "
    "Do not assume that any brief is defective. The cases are unrelated; do not share evidence. "
    "Return one line per case: case ID|KEEP|candidate-1|reason; case ID|DISMISS|candidate-1|reason; "
    "or case ID|WITHHOLD|candidate-1|reason. The reason must state the actual scope and what "
    "makes the proposed counterexample valid, invalid or unresolved."
)
PAIRINGS = (
    (("compact", "transfer-04", "explanations"), ("compact", "transfer-02", "explanations"),
     ("fresh", "dev-08", "applications")),
    (("compact", "transfer-06", "explanations"), ("compact", "transfer-05", "explanations"),
     ("fresh", "dev-05", "applications")),
)


def materials(folder, case, role):
    task = read(folder / "task-results.json")[case]["tasks"][role]
    key = read(folder / "grading-key.json")[case]
    if not task["verified"] or len(task["findings"]) != 1 or task["findings"][0]["kind"] != "material_correction":
        raise ValueError("a consistency check requires one verified prior material finding")
    requests = read(folder / "requests.json")
    batches = read(folder / "assignment.json")
    request_id, = (label for label, slot in batches.items() if slot["role"] == role and case in slot["cases"])
    original = requests[request_id]["input"]
    position = next(index for index, row in enumerate(original) if row["content"] == f"Case ID: {case}")
    packet = original[position + 1]
    notes = {"candidate-1": task["findings"][0], "evidence_checks": task["evidence_checks"]}
    return packet, notes, key


def build(compact, fresh):
    policy, separator, _ = INSTRUCTION.partition("\n\nStart the final answer")
    if not separator:
        raise ValueError("holistic policy boundary changed")
    jobs, inventory, grading = {}, {}, {}
    for index, specs in enumerate(PAIRINGS, 1):
        label = f"scope-check-{index}"
        messages = [{"role": "system", "content": policy + "\n\n" + CHECK}]
        inventory[label] = {}
        subjects = set()
        for name, original, role in specs:
            case = f"{name}-{original}"
            packet, notes, key = materials(compact if name == "compact" else fresh, original, role)
            if key["subject"] in subjects:
                raise ValueError("do not place matched variants together")
            subjects.add(key["subject"])
            messages.extend([{"role": "user", "content": f"Case ID: {case}"}, packet,
                             {"role": "user", "content": json.dumps(notes, ensure_ascii=False)}])
            inventory[label][case] = notes["candidate-1"]
            grading[case] = key
        jobs[label] = payload_for(messages, 6144)
    return jobs, inventory, grading


def collect(out, inventory):
    counts = read(out / "reservation.json")["counted"]
    report = {}
    for label, capture in read(out / "summary.json")["captures"].items():
        row = {"verified": False, "status": capture["status"]}
        report[label] = row
        if not capture["scorable"] or capture["usage"]["input_tokens"] != counts[label]:
            continue
        parsed = {}
        try:
            for line in final_text(read(out / f"{label}.response.json")).strip().splitlines():
                case, remainder = line.split("|", 1)
                if case in parsed or case not in inventory[label]:
                    raise ValueError("invalid consistency-check case ID")
                parsed[case] = classify(remainder, {"candidate-1": inventory[label][case]})["candidate-1"]
            if set(parsed) != set(inventory[label]):
                raise ValueError("one case did not receive a disposition")
        except ValueError as error:
            row["protocol_error"] = str(error)
        else:
            row.update(verified=True, case_results=parsed)
    save(out / "task-results.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("compact", "fresh", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, inventory, grading = build(args.compact, args.fresh)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", grading)
    save(args.out / "inventory.json", inventory)
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.out, inventory)


if __name__ == "__main__":
    main()
