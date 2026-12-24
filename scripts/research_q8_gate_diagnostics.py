"""Test capped projection decisions and conflicting replacement wording independently."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, receipt, split_case_output, task_row
from scripts.research_q8_task_followup import adjusted, parse_explanation
from scripts.research_task_architecture import joined


REASONING, COMPLETION = 12000, 13800
PROJECTION = ("brief-01.explanations", "brief-01.bindings", "brief-06.bindings")
DEFER = (
    "\n\nFor this task do not use MATERIAL to add, remove or change a citation. When the "
    "teaching is accurate but an unbound retained excerpt is needed, you may report "
    "DEFER_BINDING|claim ID|retained excerpt ID|short exact quote|why the wording can stay. "
    "Follow any such observation with CLEAR|reason if there is no actual inference error. "
    "Use the two ordinary CHECK lines. A real inference error still requires MATERIAL; "
    "an attachment can only be proposed independently by the binding role."
)
MERGE = (
    "Review each complete brief independently. At the specified location produce one sufficient "
    "replacement for the verified defect. Proposed replacements are hypotheses, not instructions. "
    "Evaluate exactly what each would teach. Retain relevant scope in the original evidence and do "
    "not turn a sufficient condition into a necessary one. Explain when the record is insufficient "
    "to determine a real outcome, instead of saying the outcome cannot occur. Preserve unaffected "
    "material. Do not change evidence bindings or introduce a new claim. Return CASE|EDIT|claim ID|"
    "replacement teaching text|evidence-based justification, or CASE|WITHHOLD|claim ID|reason. "
    "One line per case. Do not share evidence or conclusions between cases."
)
REPAIRS = (("compact", "transfer-02", "conclusion[0]"),
           ("compact", "transfer-05", "conclusion[0]"),
           ("fresh", "dev-07", "example/result[0]"))


def projection(call, prior, out):
    source = prior / "history"
    prior_results = read(source / "final-results.json")
    results = {label.split(".", 1)[0]: prior_results[label.split(".", 1)[0]] for label in PROJECTION}
    requests = read(source / "requests.json")
    out.mkdir()
    call.out = out
    for label in PROJECTION:
        case, role = label.split(".", 1)
        messages = read(source / f"{label}.input.json")["request"]["messages"]
        if messages[1:] != requests[label]["input"][1:]:
            raise ValueError("the original complete packet changed")
        if role == "explanations":
            messages = adjusted(messages, DEFER)
        status = receipt(call, label, messages, reasoning=REASONING, completion=COMPLETION)
        packet = json.loads(messages[1]["content"])
        text = final_text(out, label) if status["scorable"] else ""
        row = (parse_explanation(status, text, packet, anchored=False, retain_overlaps=True)
               if role == "explanations" else task_row(role, status, text, packet, presentation=True))
        results[case]["tasks"][role] = row
        results[case] = joined(results[case]["tasks"])
    save(out / "task-results.json", results)


def merge_input(prior):
    messages = [{"role": "system", "content": MERGE}]
    inventory = {}
    for suite, case, locus in REPAIRS:
        source = prior / suite
        result = read(source / "final-results.json")[case]
        if result["disposition"] != "material_correction" or not all(r["verified"] for r in result["tasks"].values()):
            raise ValueError("only verified same-target material reports can enter this comparison")
        alternatives = read(source / "repair-targets.json")[case][locus]["replacement_options"]
        if len(alternatives) < 2:
            raise ValueError("expected two independent original proposals")
        request = read(source / "isolated-packets/requests.json")[f"{case}.packet"]["input"][1]
        messages.extend([{"role": "user", "content": f"CASE {case}; edit target {locus}"},
                         request, {"role": "user", "content": json.dumps(alternatives, ensure_ascii=False)}])
        inventory[case] = locus
    return messages, inventory


def merge_repairs(call, prior, out):
    messages, inventory = merge_input(prior)
    out.mkdir()
    call.out = out
    save(out / "inventory.json", inventory)
    status = receipt(call, "replacement-comparison", messages, reasoning=REASONING, completion=COMPLETION)
    report = {"verified": False, "status": status["status"]}
    if status["scorable"]:
        report = replacement_results(final_text(out, "replacement-comparison"), status, inventory)
    save(out / "repair-comparison.json", report)


def replacement_results(text, status, inventory):
    report = {"verified": False, "status": status["status"]}
    if status["scorable"]:
        try:
            proposals = {}
            groups = split_case_output(text, inventory, presentation=True)
            for case, lines in groups.items():
                line, = lines
                action, location, text = [field.strip() for field in line.split("|", 2)]
                if location != inventory[case] or not text:
                    raise ValueError("edit must preserve the verified target")
                if action == "EDIT":
                    replacement, reason = [field.strip() for field in text.split("|", 1)]
                    if not replacement or not reason:
                        raise ValueError("replacement and reason both required")
                    proposals[case] = {"replacement": replacement, "reason": reason, "location": location}
                elif action == "WITHHOLD":
                    proposals[case] = {"withhold": text, "location": location}
                else:
                    raise ValueError("unknown repair action")
        except (KeyError, ValueError) as error:
            report["protocol_error"] = str(error)
        else:
            report.update(verified=True, proposals=proposals)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "study.json", {"prior": str(args.prior), "reasoning": REASONING, "completion": COMPLETION})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        projection(call, args.prior, args.out / "projection")
        merge_repairs(call, args.prior, args.out / "repair-comparison")


if __name__ == "__main__":
    main()
