"""Discriminate incomplete outcome checking from citation-role confusion on Q8."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import (
    CONTEXT, REASONING, final_text, receipt, task_row,
)
from scripts.research_task_anchors import exact_claims
from scripts.research_task_architecture import joined
from scripts.research_task_fact_relations import relation_result


RESULT_PROOF = (
    "\n\nBefore your ordinary CHECK and verdict lines, output one RESULT line for every "
    "example/result location, including the specific predicted outcomes. Format: "
    "RESULT|claim ID|exact full target sentence|quoted stated condition that fixes the "
    "decisive input, or MISSING|a contrast that obeys the actual stated assumptions. "
    "A label applied to an input is not itself a quantitative or qualitative condition. "
    "Show where the condition actually appears; do not assume a value or strength because "
    "the desired result is plausible. If an unfixed determinant can reverse or erase a "
    "particular stated result, reconcile that in your final verdict. Preserve valid "
    "hypotheticals and the real limits of the stated comparison."
)
BINDING_DEFER = (
    "\n\nWhen the issue is that an accurate assertion would need a different retained citation, "
    "do not issue MATERIAL or treat that unbound source as authorized support. If you notice "
    "that situation, report DEFER_BINDING|claim ID|retained excerpt ID|short exact supporting "
    "excerpt|why the wording can remain. This is an observation for the independently responsible "
    "binding role, not a repair. Keep the case-ID prefix and the two CHECK lines; follow a "
    "DEFER_BINDING-only observation with CLEAR|reason about reasoning scope. "
    "Real missing premises or incorrect entailments still require their anchored MATERIAL lines."
)


def adjusted(messages, appendix):
    system, *users = messages
    return [{**system, "content": system["content"] + appendix}, *users]


def application_text(text, packet):
    claims = exact_claims(packet)
    required = {loc for loc in claims if loc.startswith("example/result[")}
    proof, remaining = {}, []
    for line in text.splitlines():
        if not line.startswith("RESULT|"):
            remaining.append(line)
            continue
        _, loc, target, premise, contrast = [field.strip() for field in line.split("|", 4)]
        if loc not in required or loc in proof or claims[loc] != target or not premise or not contrast:
            raise ValueError("RESULT must prove one exact example result")
        proof[loc] = {"claim": target, "premise": premise, "contrast": contrast}
    if set(proof) != required:
        raise ValueError("some example results were not checked")
    return "\n".join(remaining), proof


def applications(call, prior, out, rows):
    requests = read(prior / "history/requests.json")
    out.mkdir()
    call.out = out
    for case in ("brief-03", "brief-07"):
        role = "applications"
        label = f"{case}.{role}"
        messages = adjusted(requests[label]["input"], RESULT_PROOF)
        packet = json.loads(messages[1]["content"])
        status = receipt(call, label, messages)
        row = {"verified": False, "status": status["status"], "findings": []}
        if status["scorable"]:
            try:
                text, proof = application_text(final_text(out, label), packet)
                row = task_row(role, status, text, packet, presentation=True)
                row["result_proof"] = proof
            except ValueError as error:
                row["protocol_error"] = str(error)
        rows[case]["tasks"][role] = row
    save(out / "task-results.json", {case: joined(row["tasks"]) for case, row in rows.items()})


def explanation(call, prior, out, rows):
    out.mkdir()
    call.out = out
    label = "explanations-batch-1"
    original = read(prior / "compact/requests.json")[label]["input"]
    messages = adjusted(original, BINDING_DEFER)
    status = receipt(call, label, messages)
    packets = {messages[i]["content"].removeprefix("Case ID: "): json.loads(messages[i + 1]["content"])
               for i in range(1, len(messages), 2)}
    groups = {case: [] for case in packets}
    if status["scorable"]:
        try:
            for line in final_text(out, label).splitlines():
                if line.strip():
                    case, text = line.split("|", 1)
                    groups[case].append(text)
        except (ValueError, KeyError) as error:
            status = {**status, "scorable": False, "protocol_error": str(error)}
    for case, text in groups.items():
        packet = packets[case]
        observations = [line.replace("DEFER_BINDING|", "COVERED_ELSEWHERE|", 1)
                        for line in text if line.startswith("DEFER_BINDING|")]
        verdict = "\n".join(line for line in text if not line.startswith("DEFER_BINDING|"))
        row = task_row("explanations", status, verdict, packet, anchored=True, presentation=True)
        if row["verified"] and observations:
            try:
                row["binding_observations"] = relation_result("\n".join(observations), packet,
                                                               presentation_quotes=True)["binding_observations"]
            except (ValueError, KeyError) as error:
                row.update(verified=False, protocol_error=str(error))
        rows[case]["tasks"]["explanations"] = row
    save(out / "task-results.json", {case: joined(row["tasks"]) for case, row in rows.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "normalized", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    h, c = (read(args.normalized / f"{name}.json") for name in ("history", "compact"))
    save(args.out / "study.json", {"prior": str(args.prior), "normalized": str(args.normalized)})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        applications(call, args.prior, args.out / "applications", h)
        explanation(call, args.prior, args.out / "explanations", c)


if __name__ == "__main__":
    main()
