"""Compare one prompt or schema order change on the four approved application packets."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, receipt
from scripts.research_q8_application_decisions import (
    APPLICATION_SCHEMA, FORWARD_SCHEMA, assignments_for, evidence_instruction, forward_assignments,
    forward_instruction, parse_application_evidence, parse_forward_predictions,
)
from scripts.research_q8_final_contracts import COMPLETION, REASONING
from scripts.research_q8_json_roles import DETERMINANT_SCREEN
from scripts.research_q8_runtime_repeat import ARMS


GUARD = ("Do not assume a label fixes an input's strength or value. "
         "A simple description of the conclusion is not an input condition.")


def prepare(prior, arm, *, acoustics_only=False):
    jobs = {}
    for panel, labels in DETERMINANT_SCREEN.items():
        if acoustics_only and panel != "history":
            continue
        for label in labels:
            source = prior / panel
            request = read(source / f"{label}.input.json")["request"]
            system, brief = request["messages"]
            schema = request["response_format"]["json_schema"]["schema"]
            if (system["role"], brief["role"]) != ("system", "user") or "complete_brief" not in json.loads(
                    brief["content"]):
                raise ValueError("expected an unchanged complete brief")
            if tuple(schema["properties"]) != ("checks", "findings", "results", "summary", "unresolved"):
                raise ValueError("expected the original integrated schema order")
            if request != {"messages": [system, brief], "response_format": request["response_format"],
                           "cache_prompt": False, "max_tokens": COMPLETION, "seed": 437, "temperature": 1.0}:
                raise ValueError("unexpected settings in original application request")
            if arm == "guard":
                system = {**system, "content": system["content"] + "\n" + GUARD}
            if arm == "proof-first":
                existing = schema["properties"]
                ordered = ("checks", "results", "findings", "summary", "unresolved")
                schema = {**schema, "properties": {key: existing[key] for key in ordered}}
            if arm == "observations":
                packet = json.loads(brief["content"])
                system = {**system, "content": evidence_instruction(assignments_for(packet))}
                schema = APPLICATION_SCHEMA
            if arm == "forward":
                packet = json.loads(brief["content"])
                system = {**system, "content": forward_instruction(forward_assignments(packet))}
                schema = FORWARD_SCHEMA
            jobs[f"{panel}.{label}"] = {
                "messages": [system, brief], "schema": schema,
                "expected_render": read(source / f"{label}.preflight.json") if arm == "original" else None,
            }
    return jobs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        cli.add_argument(f"--{name}", type=Path, required=True)
    cli.add_argument("--arm", choices=("original", "guard", "proof-first", "observations", "forward"), required=True)
    cli.add_argument("--sharing", choices=tuple(ARMS), required=True)
    cli.add_argument("--acoustics-only", action="store_true")
    args = cli.parse_args()
    if args.acoustics_only and args.arm != "observations":
        cli.error("--acoustics-only is for the targeted observations retest")
    jobs = prepare(args.prior, args.arm, acoustics_only=args.acoustics_only)
    parser = {"observations": parse_application_evidence, "forward": parse_forward_predictions}.get(args.arm)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "study.json", {"arm": args.arm, "sharing": args.sharing, "prior": str(args.prior),
                                  "jobs": jobs, "ordered_fields": list(next(iter(jobs.values()))["schema"]["properties"])})
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low", moe_cpu_shares=ARMS[args.sharing]) as call, sample_gpu(args.out), host_memory(
                     args.out, call.runtime_pid):
        if {key: value for key, value in call.identity.items() if key != "moe_cpu_shares"} != read(
                args.prior / "runtime.json")["model"]:
            raise ValueError("runtime or model differs from the archive")
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        results = {}
        for label, job in jobs.items():
            status = receipt(call, label, job["messages"], reasoning=REASONING, completion=COMPLETION,
                             require_trace=False, schema=job["schema"], preserve_order=True,
                             expected_render=job["expected_render"])
            fields = []
            if status.get("response_contract") == "pass":
                fields = list(json.loads(final_text(args.out, label)))
            results[label] = {"runtime_verified": status["scorable"], "response_contract": status.get("response_contract"),
                              "observed_fields": fields, "expected_fields": list(job["schema"]["properties"])}
            if parser and fields and status["scorable"]:
                try:
                    results[label].update(parser(
                        final_text(args.out, label), json.loads(job["messages"][1]["content"])))
                except (KeyError, ValueError) as error:
                    results[label]["protocol_error"] = str(error)
            save(args.out / "application-captures.json", results)


if __name__ == "__main__":
    main()
