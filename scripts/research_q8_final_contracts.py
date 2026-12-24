"""Disentangle necessary citation repairs from single-brief replacement formatting."""
import argparse
import json
from pathlib import Path
import re

from briefgen.contracts import read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, receipt, task_row
from scripts.research_q8_gate_diagnostics import COMPLETION, MERGE, REASONING, replacement_results
from scripts.research_q8_task_followup import adjusted
from scripts.research_task_architecture import joined


BINDING = (
    "\n\nUse exact excerpt IDs from this list in CHECK and CITATION: {ids}. "
    "Before proposing CITATION, identify the specific proposition that the currently authorized "
    "excerpts cannot establish together, allowing their ordinary grounded implications in the complete "
    "brief. A missing literal word is not an evidence gap. Do not add an excerpt merely because it "
    "states a supported point more explicitly or discusses a related concept. Check whether the "
    "new excerpt actually supplies the missing substantive premise. Give enough exact bindings to "
    "cover every separately asserting claim that truly lacks support."
)
SINGLE_MERGE = (
    MERGE.partition("Return CASE|")[0]
    + "Only one brief is in this call. Return exactly one line with no case ID: "
    "EDIT|claim ID|replacement teaching text|evidence-based justification, "
    "or WITHHOLD|claim ID|reason."
)
IMPLICIT_TARGET_MERGE = (
    MERGE.partition("Return CASE|")[0]
    + "Only one brief and one edit target are assigned. Do not repeat their identifiers. "
    "Return exactly one line: EDIT|replacement teaching text|evidence-based justification, "
    "or WITHHOLD|reason."
)


def projection(call, prior, out):
    source = prior / "history"
    prior_results = read(source / "gate-final-results.json")
    results = {case: prior_results[case] for case in ("brief-01", "brief-06")}
    out.mkdir()
    call.out = out
    # A CLEAR about factual wording is compatible with nonblocking source observations.
    factual = "brief-01.recorded_facts"
    factual_packet = json.loads(read(source / f"{factual}.input.json")["request"]["messages"][1]["content"])
    factual_status = read(source / f"{factual}.verification.json")
    result = task_row("recorded_facts", factual_status, final_text(source, factual), factual_packet, presentation=True)
    save(out / "factual-offline.json", result)
    results["brief-01"]["tasks"]["recorded_facts"] = result
    for case in ("brief-01", "brief-06"):
        label = f"{case}.bindings"
        archived = read(source / f"{label}.input.json")["request"]["messages"]
        packet = json.loads(archived[1]["content"])
        ids = ", ".join(s["id"] for s in packet["retained_excerpts"])
        messages = adjusted(archived, BINDING.format(ids=ids))
        status = receipt(call, label, messages, reasoning=REASONING, completion=COMPLETION)
        text = final_text(out, label) if status["scorable"] else ""
        tasks = results[case]["tasks"]
        tasks["bindings"] = task_row("bindings", status, text, packet, presentation=True)
        results[case] = joined(tasks)
    save(out / "task-results.json", results)


def replacements(call, prior, out):
    source = prior / "fresh"
    targets = read(source / "repair-targets.json")
    packets = read(source / "isolated-packets/requests.json")
    results = read(source / "final-results.json")
    out.mkdir()
    call.out = out
    reports = {}
    for case in ("dev-04", "dev-05", "dev-07"):
        locus, = targets[case]
        alternatives = targets[case][locus]["replacement_options"]
        if results[case]["disposition"] != "material_correction" or len(alternatives) < 2:
            raise ValueError("expected distinct verified proposals at one target")
        messages = [{"role": "system", "content": SINGLE_MERGE},
                    packets[f"{case}.packet"]["input"][1],
                    {"role": "user", "content": f"Edit target {locus}\n" + json.dumps(alternatives)}]
        status = receipt(call, case, messages, reasoning=REASONING, completion=COMPLETION)
        text = final_text(out, case) if status["scorable"] else ""
        reports[case] = single_replacement_result(text, status, case, locus)
        save(out / "repair-comparison.json", reports)


def locator_only(text, locus, section_alias=None):
    text = text.strip(' `\"“”')
    return bool(text and (text in {locus, section_alias}
                          or re.fullmatch(r"(?:introduction|conclusion|steps/\d+|visible_relationships/\d+|"
                                          r"example/(?:scenario|assumptions|result|limits)|"
                                          r"transfer/(?:question|answer|reasoning))\[\d+\]|facts/f\d+", text)))


def single_replacement_result(text, status, case, locus, *, implicit_target=False, section_alias=None):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) == 1 and lines[0].startswith(("EDIT|", "WITHHOLD|")):
        line = lines[0]
        if implicit_target:
            action, *fields = line.split("|")
            needed = 2 if action == "EDIT" else 1
            if len(fields) == needed:
                line = "|".join([action, locus, *fields])
            elif len(fields) == needed + 1 and section_alias and fields[0] == section_alias:
                line = "|".join([action, locus, *fields[1:]])
        text = f"{case}|{line}"
    report = replacement_results(text, status, {case: locus})
    if not report["verified"]:
        return report
    if locator_only(report["proposals"][case].get("replacement", ""), locus, section_alias):
        return {"verified": False, "status": status["status"],
                "protocol_error": "an edit target is not replacement teaching text"}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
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
        replacements(call, args.prior, args.out / "replacements")


if __name__ == "__main__":
    main()
