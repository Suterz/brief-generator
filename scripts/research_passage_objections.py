"""Adjudicate proposed material edits without exposing independent grades."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_benchmark_scope import check_active_key, check_active_request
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
ACTION_TYPES = (
    "\n\nUse KEEP only for a material change to what the brief teaches. A useful repair action can "
    "still be mislabeled as material. If the proposed action only changes source attachments and the "
    "brief's wording can remain exactly as written, use BIND_ONLY|candidate ID|retained excerpt ID|"
    "why the claim is accurate and only its binding is incomplete. Use DISMISS for optional or "
    "unsupported changes. The BIND_ONLY label applies to the proposed candidate; it will only be "
    "accepted when the evidence task independently found the same missing binding."
)


def candidates_for(row, *, factual_only=False, recorded_overlap=False):
    group = {name: task for name, task in row["tasks"].items() if task["verified"]}
    confirmed = {finding["location"] for owner, task in group.items() if owner != "recorded_facts"
                 for finding in task["findings"] if finding["kind"] == "material_correction"}
    factual_locations = {finding["location"] for finding in group.get("recorded_facts", {}).get("findings", [])
                         if finding["kind"] == "material_correction"}
    candidates = [(owner, offset, finding) for owner, task in group.items()
                  for offset, finding in enumerate(task["findings"])
                  if finding["kind"] == "material_correction" and (
                      (not factual_only and not recorded_overlap)
                      or (factual_only and owner == "recorded_facts" and finding["location"] not in confirmed)
                      or (recorded_overlap and finding["location"] in factual_locations)
                  )]
    if row["disposition"] == "incomplete":
        return {}
    return {f"candidate-{n}": item for n, item in enumerate(candidates, 1)}


def objection_messages(packet, labels, *, typed_actions):
    policy, separator, _ = INSTRUCTION.partition("\n\nStart the final answer")
    if not separator:
        raise ValueError("the holistic verdict-format boundary changed")
    message = json.dumps({label: data[2] for label, data in labels.items()}, ensure_ascii=False)
    full_proof = PROOF + (ACTION_TYPES if typed_actions else "")
    return [{"role": "system", "content": policy + "\n\n" + full_proof}, packet,
            {"role": "user", "content": "Proposed findings to test:\n" + message}]


def prepare(prior, typed_actions=False, packet_source=None, factual_only=False, recorded_overlap=False):
    packet_source = packet_source or prior
    key = read(prior / "grading-key.json")
    check_active_key(key)
    if read(packet_source / "grading-key.json") != key:
        raise ValueError("original packets and updated findings belong to different cohorts")
    requests = read(packet_source / "requests.json")
    for payload in requests.values():
        check_active_request(payload["input"])
    results = read(prior / "task-results.json")
    if results.keys() != key.keys():
        raise ValueError("unmatched findings inventory")
    jobs, inventory = {}, {}
    for case, row in results.items():
        labels = candidates_for(row, factual_only=factual_only, recorded_overlap=recorded_overlap)
        if not labels:
            continue
        packet = next(payload["input"][1] for label, payload in requests.items() if label.startswith(case + "."))
        jobs[case] = payload_for(objection_messages(packet, labels, typed_actions=typed_actions), 6144)
        inventory[case] = labels
    return jobs, inventory, results


def classify(text, inventory, *, typed_actions=False):
    decisions = {}
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        action, label, explanation = [field.strip() for field in line.split("|", 2)]
        if label not in inventory or label in decisions or not explanation:
            raise ValueError("invalid objection disposition")
        if action == "BIND_ONLY" and typed_actions:
            source, reason = [field.strip() for field in explanation.split("|", 1)]
            if not source or not reason:
                raise ValueError("binding-only decision requires an exact retained source and reason")
            decisions[label] = {"action": action, "source": source, "reason": reason}
        elif action in {"KEEP", "DISMISS", "WITHHOLD"}:
            decisions[label] = {"action": action, "reason": explanation}
        else:
            raise ValueError("unrecognized objection disposition")
    if set(decisions) != set(inventory):
        raise ValueError("an objection was left unresolved")
    return decisions


def matching_binding(tasks, location, source):
    return any(item["kind"] == "citation_repair" and item["location"] == location and item["source"] == source
               for task in tasks.values() if task["verified"] for item in task["findings"])


def apply_decisions(row, inventory, checked, verifier):
    removal = {}
    for label, (group, offset, item) in inventory.items():
        action = checked[label]["action"]
        if action == "DISMISS":
            removal.setdefault(group, set()).add(offset)
        elif action == "BIND_ONLY":
            source = checked[label]["source"]
            if matching_binding(row["tasks"], item["location"], source):
                removal.setdefault(group, set()).add(offset)
            else:
                verifier["findings"].append({"kind": "withhold", "reason":
                                             "No verified matching citation repair for " + item["location"]})
        elif action == "WITHHOLD":
            verifier["findings"].append({"kind": "withhold", "reason": checked[label]["reason"]})
    for group, offsets in removal.items():
        current = row["tasks"][group]
        current["findings"] = [item for n, item in enumerate(current["findings"]) if n not in offsets]


def collect(out, expected, results, *, typed_actions=False):
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    for case, inventory in expected.items():
        capture = captures[case]
        verifier = {"verified": False, "findings": [], "status": capture["status"]}
        row = results[case]
        if capture["scorable"] and counts[case] == capture["usage"]["input_tokens"]:
            try:
                checked = classify(final_text(read(out / f"{case}.response.json")), inventory,
                                   typed_actions=typed_actions)
            except ValueError as error:
                verifier["protocol_error"] = str(error)
            else:
                verifier.update(verified=True, dispositions=checked)
                apply_decisions(row, inventory, checked, verifier)
        row["tasks"]["objection_check"] = verifier
        row["disposition"] = decide(row["tasks"].values())
        if row.get("unmatched_binding_observations") and row["disposition"] != "incomplete":
            row["disposition"] = "withhold"
    save(out / "task-results.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--typed-actions", action="store_true")
    parser.add_argument("--packet-source", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--factual-only", action="store_true",
                           help="verify material items unique to the recorded-facts role")
    selection.add_argument("--recorded-overlap", action="store_true",
                           help="verify all material items at a location with a factual objection")
    args = parser.parse_args()
    os.umask(0o077)
    jobs, inventory, results = prepare(args.prior, args.typed_actions, args.packet_source, args.factual_only,
                                       args.recorded_overlap)
    if not jobs:
        print("No verified material objections to adjudicate.")
        return
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", read(args.prior / "grading-key.json"))
    save(args.out / "candidates.json", inventory)
    selector = ("unique factual material" if args.factual_only else
                "locations with a factual objection" if args.recorded_overlap else "all material")
    save(args.out / "source.json", {"prior": str(args.prior), "packet_source": str(args.packet_source or args.prior),
                                  "selector": selector})
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.out, inventory, results, typed_actions=args.typed_actions)


if __name__ == "__main__":
    main()
