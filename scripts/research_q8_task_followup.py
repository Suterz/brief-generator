"""Discriminate incomplete outcome checking from citation-role confusion on Q8."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import (
    CONTEXT, REASONING, compact, final_text, receipt, task_row,
)
from scripts.research_task_anchors import ANCHOR, exact_claims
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
RESULT_PROOF_CONDITIONAL = (
    "\n\nBefore the two CHECK lines and verdict, give one RESULT line for each example/result sentence. "
    "If the controlling premise is supplied, use RESULT|claim ID|exact full target sentence|quoted stated "
    "condition or authorized evidence that fixes the decisive input. If a decisive premise is missing, "
    "use RESULT|claim ID|exact full target sentence|MISSING|a concrete contrast that obeys the supplied "
    "conditions and changes the result. Do not assume a label fixes an input's strength or value. A simple "
    "description of the conclusion is not an input condition. The two CHECK lines still require a "
    "contrast or scope boundary. Keep valid hypotheticals and distinguish optional precision from errors. "
    "Only add supplemental transfer/answer checks if they quote the exact full assigned claim."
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
FRESH_HASHES = (
    "f4d20614a978f61e63d3c8373959d153db7ce52ac78a65370c16b70a56ac940e",
    "621583eb5be7638f550d1d73b407c7652b8fe08420e9b3dc43a6790693d86a43",
    "9a021931df08aae491dbcd06b51753bd4c74e1c235ba26dd5992f9c54ceb227e",
)


def adjusted(messages, appendix):
    system, *users = messages
    return [{**system, "content": system["content"] + appendix}, *users]


def application_text(text, packet, *, allow_transfer=False, conditional_contrast=False):
    claims = exact_claims(packet)
    required = {loc for loc in claims if loc.startswith("example/result[")}
    allowed = required | ({loc for loc in claims if loc.startswith("transfer/answer[")} if allow_transfer else set())
    proof, remaining = {}, []
    for line in text.splitlines():
        if not line.startswith("RESULT|"):
            remaining.append(line)
            continue
        fields = [field.strip() for field in line.split("|", 4)]
        if conditional_contrast and len(fields) == 4 and fields[3] != "MISSING":
            fields.append("")
        _, loc, target, premise, contrast = fields
        if (loc not in allowed or loc in proof or claims[loc] != target or not premise
                or (not contrast and (not conditional_contrast or premise == "MISSING"))):
            raise ValueError("RESULT must prove one exact example result")
        proof[loc] = {"claim": target, "premise": premise, "contrast": contrast}
    if not required <= proof.keys():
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
        text = final_text(out, label) if status["scorable"] else ""
        rows[case]["tasks"][role] = parse_application(role, status, text, packet)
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
        rows[case]["tasks"]["explanations"] = parse_explanation(status, "\n".join(text), packets[case])
    save(out / "task-results.json", {case: joined(row["tasks"]) for case, row in rows.items()})


def parse_application(role, status, text, packet, *, allow_transfer=False, conditional_contrast=False,
                      combined_check_text=False):
    if not status["scorable"]:
        return task_row(role, status, "", packet, presentation=True)
    try:
        verdict, proof = application_text(text, packet, allow_transfer=allow_transfer,
                                          conditional_contrast=conditional_contrast)
    except ValueError as error:
        return {"verified": False, "status": status["status"], "findings": [], "protocol_error": str(error)}
    return {**task_row(role, status, verdict, packet, presentation=True, combined_check_text=combined_check_text),
            "result_proof": proof}


def parse_explanation(status, text, packet, *, anchored=True, retain_overlaps=False, combined_check_text=False):
    observations = [line.replace("DEFER_BINDING|", "COVERED_ELSEWHERE|", 1)
                    for line in text.splitlines() if line.startswith("DEFER_BINDING|")]
    verdict = "\n".join(line for line in text.splitlines() if not line.startswith("DEFER_BINDING|"))
    row = task_row("explanations", status, verdict, packet, anchored=anchored, presentation=True,
                   retain_overlaps=retain_overlaps, combined_check_text=combined_check_text)
    if row["verified"] and observations:
        try:
            row["binding_observations"] = relation_result("\n".join(observations), packet,
                                                           presentation_quotes=True)["binding_observations"]
        except (ValueError, KeyError) as error:
            row.update(verified=False, protocol_error=str(error))
    return row


def adapt_fresh(role, messages):
    if role == "applications":
        return adjusted(messages, RESULT_PROOF + "\nIn a batch prefix each RESULT line with its case ID.")
    if role == "explanations":
        anchor = "" if ANCHOR in messages[0]["content"] else ANCHOR
        return adjusted(messages, anchor + BINDING_DEFER)
    return messages


def parse_fresh(role, status, text, packet):
    if role == "applications":
        return parse_application(role, status, text, packet, allow_transfer=True)
    if role == "explanations":
        return parse_explanation(status, text, packet)
    return task_row(role, status, text, packet, presentation=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("prior", "normalized", "fresh"):
        parser.add_argument(f"--{name}", type=Path)
    args = parser.parse_args()
    if args.fresh:
        fresh = [read(args.fresh / f"{name}.json") for name in ("requests", "grading-key", "assignment")]
        if tuple(digest(x) for x in fresh) != FRESH_HASHES:
            raise ValueError("frozen Astra transfer panel changed")
        info = {"fresh_astra": str(args.fresh), "sha256": FRESH_HASHES}
    else:
        if not args.prior or not args.normalized:
            parser.error("provide --fresh or both --prior and --normalized")
        h, c = (read(args.normalized / f"{name}.json") for name in ("history", "compact"))
        info = {"prior": str(args.prior), "normalized": str(args.normalized)}
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "study.json", info)
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        if args.fresh:
            compact(call, args.out / "fresh", *fresh, adapter=adapt_fresh, parser=parse_fresh)
        else:
            applications(call, args.prior, args.out / "applications", h)
            explanation(call, args.prior, args.out / "explanations", c)


if __name__ == "__main__":
    main()
