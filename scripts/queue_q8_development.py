"""Server-side queue for the frozen compact development split, behind the clean Q8 gate."""
import argparse
import fcntl
import os
from pathlib import Path
import select

from briefgen.contracts import digest, read, save
from scripts.research_capacity import development_cases
from scripts.research_holistic import api, host_memory, messages_for, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, REASONING, compact
from scripts.research_openai_r1 import payload_for
from scripts.research_q8_clean_gate import adapted_messages, parse, repair_targets
from scripts.research_q8_inputs import COUNTS, PANELS, PINS
from scripts.research_task_architecture import SCOPES, instruction
from scripts.research_task_batches import batch


def wait_for_worker(pid_file):
    try:
        fd = os.pidfd_open(int(pid_file.read_text().strip()))
    except ProcessLookupError:
        return
    with os.fdopen(fd, "rb") as worker:
        select.select([worker], [], [])


def check_gate(panel):
    keys = {}
    for suite in PANELS:
        path = panel / suite / "grading-key.json"
        if not path.is_file():
            return [f"{suite}: missing grading key"]
        keys[suite] = read(path)
    combined = {f"{suite}/{case}": row for suite, key in keys.items() for case, row in key.items()}
    if digest(combined) != PINS["matched"][1]:
        return [f"expected the active {sum(COUNTS['matched'][:3])}-case matched key, found {len(combined)} cases"]
    issues = []
    for suite, key in keys.items():
        folder = panel / suite
        if not all((folder / f"{name}.json").is_file()
                   for name in ("final-results", "repair-targets")):
            issues.append(f"{suite}: missing final receipts")
            continue
        result, repairs = (read(folder / f"{name}.json") for name in ("final-results", "repair-targets"))
        if set(key) != set(result) or not repairs.keys() <= key.keys():
            issues.append(f"{suite}: mismatched case inventory")
            continue
        for case, expected in key.items():
            row = result[case]
            if (row["disposition"] != expected["expected"] or
                    not all(task["verified"] for task in row["tasks"].values())):
                issues.append(f"{suite}/{case}: expected {expected['expected']}, got {row['disposition']}")
            elif row["disposition"] in {"material_correction", "citation_repair"} and not repairs.get(case):
                issues.append(f"{suite}/{case}: missing proposed repair")
    return issues


def plan(development):
    commitment = read(Path(__file__).resolve().parents[1] / "benchmarks/holistic-commitments.json")
    packets, key = development_cases(development, commitment["development"])
    subjects = sorted({row["subject"] for row in key.values()})
    if len(packets) != 40 or len(subjects) != 20:
        raise ValueError("expected original compact development split only")
    cohorts = []
    for offset in range(0, len(subjects), 4):
        selected = {case: row for case, row in key.items() if row["subject"] in subjects[offset:offset + 4]}
        roles, single = {}, {}
        for case in selected:
            packet = packets[case]
            body = packet["complete_brief"]
            roles[case] = [role for role in SCOPES if role != "applications"
                           or body["example"] is not None or body["transfer"] is not None]
            for role in roles[case]:
                single[f"{case}.{role}"] = payload_for(messages_for(packet, instruction(role, candidate=True)), 6144)
        requests, assignment = batch(single, selected, roles, anchor_explanations=True)
        cohorts.append((requests, selected, assignment))
    return cohorts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "gate", "development", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    cohorts = plan(args.development)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "queue.json", {"state": "waiting-for-clean-gate", "clean_gate": str(args.gate),
                                  "development_cases": 40, "independent_grading_pending": True})
    print("Verified the frozen 40-case plan; waiting for the 18-case worker.", flush=True)
    wait_for_worker(args.gate / "worker.pid")
    issues = check_gate(args.gate / "panel")
    if issues:
        save(args.out / "queue.json", {"state": "held-after-clean-gate", "issues": issues})
        print("40-case replay held:", *issues, sep="\n", flush=True)
        return
    save(args.out / "queue.json", {"state": "running", "independent_grading_pending": True})
    with (args.root / "reviewer-v8/qualification-worker.lock").open("a") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX)
        run_development(args.root, args.out, cohorts)
    save(args.out / "queue.json", {"state": "completed", "independent_grading_pending": True})


def run_development(root, output, cohorts):
    with serving("deepseek-q8", root, output, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(output), host_memory(output, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(output / "runtime.json", {"model": call.identity, "props": props})
        for i, values in enumerate(cohorts, 1):
            out = output / f"cohort-{i:02}"
            compact(call, out, *values, adapter=lambda role, msg: adapted_messages(role, msg, batched=True),
                    parser=lambda role, status, text, packet: parse(role, status, text, packet, batched=True))
            save(out / "repair-targets.json", repair_targets(read(out / "final-results.json")))


if __name__ == "__main__":
    main()
