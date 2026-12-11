"""Adjudicate proposed material edits without exposing independent grades."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_fixed_findings import decide
from scripts.research_openai_baseline import INSTRUCTION, reserve_and_run
from scripts.research_openai_r1 import final_text, payload_for


PROOF = (
    "Each candidate is a proposed material finding, not established fact. Test each independently "
    "against the original objective, brief and authorized excerpts. First recover the most natural "
    "reading under the complete brief and explicit qualifiers. Ask whether an ordinary learner would "
    "acquire a false understanding at that scope, or whether the edit is precision that improves "
    "another valid reading. If the objection concerns a prediction, show why an alternative stays "
    "inside the stated premises and changes the asserted result. Do not dismiss a real error simply "
    "because the overall educational point is useful. Judge only the proposed material findings; "
    "do not substitute new findings or change citation-only proposals.\n\n"
    "Output exactly one line per candidate: KEEP|candidate ID|specific established false inference "
    "or missing premise; DISMISS|candidate ID|reason this is optional or unsupported; or "
    "WITHHOLD|candidate ID|reason the evidence does not resolve materiality."
)


def prepare(prior):
    policy, separator, _ = INSTRUCTION.partition("\n\nStart the final answer")
    if not separator:
        raise ValueError("the holistic verdict-format boundary changed")
    results = read(prior / "task-results.json")
    requests = read(prior / "requests.json")
    jobs, inventory = {}, {}
    for case, row in results.items():
        group = {name: task for name, task in row["tasks"].items() if task["verified"]}
        candidates = [(owner, offset, finding) for owner, task in group.items()
                      for offset, finding in enumerate(task["findings"]) if finding["kind"] == "material_correction"]
        if not candidates or row["disposition"] == "incomplete":
            continue
        labels = {f"candidate-{n}": item for n, item in enumerate(candidates, 1)}
        packet = next(payload["input"][1] for label, payload in requests.items() if label.startswith(case + "."))
        message = json.dumps({label: data[2] for label, data in labels.items()}, ensure_ascii=False)
        jobs[case] = payload_for([{"role": "system", "content": policy + "\n\n" + PROOF}, packet,
                                  {"role": "user", "content": "Proposed findings to test:\n" + message}], 6144)
        inventory[case] = labels
    return jobs, inventory, results


def classify(text, inventory):
    decisions = {}
    for line in text.strip().splitlines():
        action, label, reason = [field.strip() for field in line.split("|", 2)]
        if label not in inventory or label in decisions or action not in {"KEEP", "DISMISS", "WITHHOLD"} or not reason:
            raise ValueError("invalid objection disposition")
        decisions[label] = {"action": action, "reason": reason}
    if set(decisions) != set(inventory):
        raise ValueError("an objection was left unresolved")
    return decisions


def collect(out, expected, results):
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    for case, inventory in expected.items():
        capture = captures[case]
        verifier = {"verified": False, "findings": [], "status": capture["status"]}
        row = results[case]
        removal = {}
        if capture["scorable"] and counts[case] == capture["usage"]["input_tokens"]:
            try:
                checked = classify(final_text(read(out / f"{case}.response.json")), inventory)
            except ValueError as error:
                verifier["protocol_error"] = str(error)
            else:
                verifier.update(verified=True, dispositions=checked)
                for label, (group, offset, _item) in inventory.items():
                    action = checked[label]["action"]
                    if action == "DISMISS":
                        removal.setdefault(group, set()).add(offset)
                    elif action == "WITHHOLD":
                        verifier["findings"].append({"kind": "withhold", "reason": checked[label]["reason"]})
        for group, offsets in removal.items():
            current = row["tasks"][group]
            current["findings"] = [item for n, item in enumerate(current["findings"]) if n not in offsets]
        row["tasks"]["objection_check"] = verifier
        row["disposition"] = decide(row["tasks"].values())
    save(out / "task-results.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, inventory, results = prepare(args.prior)
    if not jobs:
        print("No verified material objections to adjudicate.")
        return
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", read(args.prior / "grading-key.json"))
    save(args.out / "candidates.json", inventory)
    save(args.out / "source.json", {"prior": str(args.prior)})
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.out, inventory, results)


if __name__ == "__main__":
    main()
