"""Execute the single-brief reviewer with native JSON in every semantic stage."""
import argparse
from functools import partial
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, historical, receipt
from scripts.research_passage_objections import PROOF, apply_decisions, prepare
from scripts.research_q8_clean_gate import consolidate_repairs, repair_targets
from scripts.research_q8_final_contracts import COMPLETION, REASONING
from scripts.research_q8_json_repair import decode
from scripts.research_q8_json_roles import (
    TEXT, instruction, nonblank, obj, parse_role, result_targets, schema_for,
)
from scripts.research_q8_single_brief import CONFIG, input_panels
from scripts.research_task_architecture import SCOPES, joined


ADJUDICATION = (
    "Return an action and reason for each candidate. KEEP is for a necessary material change. "
    "DISMISS is for optional or unsupported edits. WITHHOLD is for a genuinely unresolved objection. "
    "BIND_ONLY means the wording stays intact and only a source attachment is needed; for it give "
    "the exact retained excerpt ID in source. It only removes a material objection if the binding "
    "role independently found the same missing binding. Omit source for other actions."
)
DECISION = obj({"action": {"enum": ["KEEP", "DISMISS", "WITHHOLD", "BIND_ONLY"]},
                "reason": TEXT, "source": TEXT}, ("source",))


def decision_schema(items):
    if len(items) == 1:
        return DECISION
    return obj({label: DECISION for label in items})


def parse_adjudication(text, items):
    raw = decode(text, decision_schema(items))
    if len(items) == 1:
        raw = {next(iter(items)): raw}
    for row in raw.values():
        row["reason"] = nonblank(row["reason"])
        if (row["action"] == "BIND_ONLY") != ("source" in row):
            raise ValueError("only an independently matched binding-only decision may name a source")
        if "source" in row:
            row["source"] = nonblank(row["source"])
    return raw


def adjudication_messages(messages, assigned):
    system, *remaining = messages
    policy = system["content"].split("\n\n" + PROOF, 1)[0]
    contract = PROOF.split("Output exactly one line", 1)[0].strip()
    format_note = ("Return one object; do not repeat the single candidate ID." if len(assigned) == 1
                   else "Return an object keyed by every supplied candidate ID.")
    return [{**system, "content": f"{policy}\n\n{contract}\n\n{ADJUDICATION}\n{format_note}"}, *remaining]


def adjudicate_json(call, out, prior, packet_source, *, capture):
    jobs, candidates, results = prepare(prior, typed_actions=True, recorded_overlap=True,
                                        packet_source=packet_source)
    stage = out / "adjudication"
    stage.mkdir()
    call.out = stage
    save(stage / "candidates.json", candidates)
    for case, job in jobs.items():
        assigned = candidates[case]
        messages = adjudication_messages(job["input"], assigned)
        status = capture(call, case, messages, schema=decision_schema(assigned))
        row = results[case]
        verdict = {"verified": False, "findings": [], "status": status["status"]}
        if status["scorable"]:
            try:
                selected = parse_adjudication(final_text(stage, case), assigned)
            except ValueError as error:
                verdict["protocol_error"] = str(error)
            else:
                verdict.update(verified=True, dispositions=selected)
                apply_decisions(row, assigned, selected, verdict)
        row["tasks"]["objection_check"] = verdict
        results[case] = joined(row["tasks"])
    save(out / "final-results.json", results)


def task_plan(packets, *, reference_37d9bf9=False):
    jobs, assignment = {}, {}
    for case, message in packets.items():
        packet = json.loads(message["content"])
        body = packet["complete_brief"]
        assignment[case] = [role for role in SCOPES if role != "applications" or
                            body["example"] is not None or body["transfer"] is not None]
        for role in assignment[case]:
            application = role == "applications"
            targets = result_targets(packet) if application else None
            jobs[f"{case}.{role}"] = {
                "input": [{"role": "system", "content": instruction(
                    role, packet, premise_quote=application, targets=targets, integrated=True,
                    reference_37d9bf9=reference_37d9bf9)}, message],
                "schema": schema_for(role, premise_quote=application, targets=targets, packet=packet,
                                     reference_37d9bf9=reference_37d9bf9),
            }
    return jobs, assignment


def parse(role, status, text, packet):
    application = role == "applications"
    return parse_role(text, status, packet, role, premise_quote=application,
                      targets=result_targets(packet) if application else None, integrated=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--suite", choices=("matched", "development", "historical"), required=True)
    cli.add_argument("--smoke", action="store_true", help="only exercise the fresh pendulum negative end to end")
    for name in ("reference", "fresh", "development"):
        cli.add_argument(f"--{name}", type=Path)
    args = cli.parse_args()
    if (args.suite == "matched" and not (args.reference and args.fresh)
            or args.suite == "development" and not args.development
            or args.smoke and args.suite != "matched"):
        cli.error("supply frozen inputs for the selected suite")
    panels = input_panels(args)
    if args.smoke:
        packets, key = panels["fresh"]
        panels = {"fresh": ({"dev-04": packets["dev-04"]}, {"dev-04": key["dev-04"]})}
    inputs = {name: (*task_plan(packets), key) for name, (packets, key) in panels.items()}
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "config.json", {**CONFIG, "format": "native JSON with keyed result proof",
                                   "suite": args.suite, "smoke": args.smoke,
                                   "request_sha256_by_panel": {name: digest(v[0]) for name, v in inputs.items()}})
    capture = partial(receipt, reasoning=REASONING, completion=COMPLETION, require_trace=False)
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        for name, (requests, assignment, key) in inputs.items():
            directory = args.out / name
            historical(call, directory, requests, key, assignment, parser=parse, allow_closure=False,
                       capture=capture, adjudicator=adjudicate_json)
            results = read(directory / "final-results.json")
            targets = repair_targets(results)
            save(directory / "repair-targets.json", targets)
            consolidate_repairs(call, directory, results, targets, capture, batched=False, single_repair=True,
                                implicit_target=True, json_output=True)


if __name__ == "__main__":
    main()
