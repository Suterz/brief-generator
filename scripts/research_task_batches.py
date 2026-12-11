"""Run the same responsibility on unrelated compact briefs in one stateless request."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
from random import Random

from briefgen.contracts import read, save
from scripts.research_openai_baseline import reserve_and_run
from scripts.research_openai_r1 import final_text
from scripts.research_task_architecture import SCOPES, build, joined, parse_task
from scripts.research_task_anchors import ANCHOR, strip_targets


ENVELOPE = (
    "\n\nApply the assigned responsibility independently to each of the complete briefs below. "
    "Each is an unrelated case with its own citation map. Never use one case's evidence or "
    "interpretation for another. For each case give the same two CHECK lines and verdict lines. "
    "Prefix each line with that case's ID and |. Do not combine or compare verdicts. "
    "Judge scope only within each individual brief."
)


def batch(single, key, inventory, *, anchor_explanations=False):
    by_subject = defaultdict(list)
    for case, row in key.items():
        by_subject[row["subject"]].append(case)
    if len(by_subject) != 4 or any(len(pair) != 2 for pair in by_subject.values()):
        raise ValueError("expected four distinct compact subjects")
    pairs = [sorted(by_subject[subject]) for subject in sorted(by_subject)]
    groups = list(zip(*pairs, strict=True))
    rng = Random(341916)
    jobs, assignment = {}, {}
    for role in SCOPES:
        for number, group in enumerate(groups, 1):
            eligible = [case for case in group if role in inventory[case]]
            if not eligible:
                continue
            cases = rng.sample(eligible, len(eligible))
            label = f"{role}-batch-{number}"
            selected = [single[f"{case}.{role}"] for case in cases]
            instruction, = {payload["input"][0]["content"] for payload in selected}
            anchor = ANCHOR if anchor_explanations and role == "explanations" else ""
            content = [{"role": "system", "content": instruction + ENVELOPE + anchor}]
            for case, payload in zip(cases, selected, strict=True):
                content.extend([{"role": "user", "content": f"Case ID: {case}"}, payload["input"][1]])
            jobs[label] = {**selected[0], "input": content}
            assignment[label] = {"cases": cases, "role": role}
    return jobs, assignment


def collect(out, assignment, single, *, candidate=False, presentation_quotes=False, prefix="",
            anchor_explanations=False):
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    cases, diagnostics = defaultdict(dict), {}
    for label, group in assignment.items():
        role = group["role"]
        capture = captures[label]
        diagnostics[label] = {"verified_reasoning": capture["scorable"], "protocol_verified": False,
                              "status": capture["status"]}
        for case in group["cases"]:
            cases[case][role] = {"verified": False, "findings": [], "status": capture["status"], "batch": label}
        if not capture["scorable"] or capture["usage"]["input_tokens"] != counts[label]:
            continue
        scoped = {case: [] for case in group["cases"]}
        try:
            for line in final_text(read(out / f"{label}.response.json")).strip().splitlines():
                case, text = line.split("|", 1)
                scoped[case].append(text)
        except (ValueError, KeyError) as error:
            diagnostics[label]["protocol_error"] = str(error)
            continue
        for case, lines in scoped.items():
            packet = json.loads(single[f"{case}.{role}"]["input"][1]["content"])
            try:
                text = "\n".join(lines)
                if anchor_explanations and role == "explanations":
                    text, targets = strip_targets(text, packet)
                else:
                    targets = {}
                cases[case][role].update(parse_task(text, packet, role, candidate=candidate,
                                                  presentation_quotes=presentation_quotes),
                                         exact_targets=targets)
            except (ValueError, KeyError) as error:
                cases[case][role]["protocol_error"] = str(error)
        diagnostics[label]["protocol_verified"] = all(cases[case][role]["verified"] for case in scoped)
    save(out / f"{prefix}batch-results.json", diagnostics)
    save(out / f"{prefix}task-results.json", {case: joined(tasks) for case, tasks in cases.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("compact", "out", "ledger"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("--validation", type=Path)
    parser.add_argument("--scope-validation", action="store_true")
    parser.add_argument("--anchor-explanations", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if args.validation is not None and not args.candidate:
        parser.error("--validation requires the frozen composed candidate")
    if args.scope_validation and args.validation is None:
        parser.error("--scope-validation also requires --validation")
    if args.anchor_explanations and not args.candidate:
        parser.error("--anchor-explanations requires the composed candidate")
    split = ("scope-validation" if args.scope_validation else
             "compact" if args.validation is None else "validation")
    single, key, inventory = build(None, None, args.compact, split, args.validation, candidate=args.candidate)
    jobs, assignment = batch(single, key, inventory, anchor_explanations=args.anchor_explanations)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", key)
    save(args.out / "assignment.json", assignment)
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.out, assignment, single, candidate=args.candidate, presentation_quotes=args.candidate,
            anchor_explanations=args.anchor_explanations)


if __name__ == "__main__":
    main()
