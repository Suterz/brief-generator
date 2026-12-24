"""Isolate JSON-schema serialization on existing single-brief Q8 repair requests."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import read, save, validate
from briefgen.runtime import sha
from scripts.research_benchmark_scope import check_active_request
from scripts.research_holistic import api, host_memory, sample_gpu, serving
from scripts.research_local_task_transfer import CONTEXT, final_text, receipt
from scripts.research_q8_final_contracts import locator_only
from scripts.research_q8_gate_diagnostics import COMPLETION, MERGE, REASONING
from scripts.research_task_anchors import exact_claims


REPAIR_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"enum": ["edit", "withhold"]},
        "replacement": {"type": "string", "minLength": 1},
        "justification": {"type": "string", "minLength": 1},
    },
    "required": ["action", "justification"],
    "additionalProperties": False,
}
REPAIR_FORMAT = (
    "Only one brief and one edit target are assigned. Do not repeat either identifier. "
    "Return a JSON object with action and justification. When action is edit, also return "
    "replacement: actual replacement teaching text for the assigned target. When action is "
    "withhold, omit replacement and explain the unresolved issue in justification."
)


def distinct_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member {key!r}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def decode(text, schema):
    return validate(schema, json.loads(text, object_pairs_hook=distinct_members, parse_constant=invalid_constant))


def parse_replacement(text, status, case, locus):
    report = {"verified": False, "status": status["status"]}
    if not status["scorable"]:
        return report
    try:
        answer = decode(text, REPAIR_SCHEMA)
        reason = answer["justification"].strip()
        if not reason:
            raise ValueError("a repair action needs a substantive justification")
        if answer["action"] == "edit":
            replacement = answer.get("replacement", "").strip()
            if not replacement or locator_only(replacement, locus, locus.partition("[")[0]):
                raise ValueError("edit requires replacement teaching text, not a locator")
            proposal = {"replacement": replacement, "reason": reason, "location": locus}
        else:
            if "replacement" in answer:
                raise ValueError("a withhold must not propose replacement wording")
            proposal = {"withhold": reason, "location": locus}
    except ValueError as error:
        report["protocol_error"] = str(error)
    else:
        report.update(verified=True, proposals={case: proposal})
    return report


def prepare(prior):
    baseline = read(prior / "repair-comparison.json")
    cases = {}
    for case in ("dev-04", "dev-05", "dev-07"):
        old = baseline[case]
        if not old["verified"] or "replacement" not in old["proposals"][case]:
            raise ValueError("pilot requires each independently sufficient original repair")
        target = old["proposals"][case]["location"]
        archive = read(prior / f"{case}.input.json")["request"]["messages"]
        check_active_request(archive)
        system, packet, assignment = archive
        prefix, separator, _ = system["content"].partition("Only one brief is in this call.")
        if not separator or not assignment["content"].startswith(f"Edit target {target}\n"):
            raise ValueError("unexpected original single-repair contract")
        cases[case] = {"target": target, "input": [{**system, "content": prefix + REPAIR_FORMAT}, packet, assignment]}
    return cases, baseline


def prepare_application_repairs(prior, grades):
    captures = read(prior / "application-captures.json")
    if set(grades) != set(captures):
        raise ValueError("need independent grades for the complete application comparison")
    jobs = {}
    for label, grade in grades.items():
        row = captures[label]
        if (not row["runtime_verified"] or row.get("response_contract") != "pass" or row.get("protocol_error")
                or grade["passed"] is not True
                or not grade["basis"].strip()
                or grade["response_sha256"] != sha(prior / f"{label}.response.json")):
            raise ValueError(f"{label}: repair requires a verified and independently graded application")
        verified_findings = [item for item in row["findings"] if item["kind"] == "material_correction"]
        if ([item["location"] for item in verified_findings] != grade["repair_targets"]
                or len(verified_findings) != len(row["findings"])):
            raise ValueError(f"{label}: repair targets disagree with the independently graded defects")
        _, packet = read(prior / f"{label}.input.json")["request"]["messages"]
        check_active_request([packet])
        claims = exact_claims(json.loads(packet["content"]))
        for index, finding in enumerate(verified_findings, 1):
            location = finding["location"]
            jobs[f"{label}.repair-{index:02}"] = {
                "target": location,
                "input": [
                    {"role": "system", "content": MERGE.partition("Return CASE|")[0] + REPAIR_FORMAT +
                     " Write the actual sentence(s) the learner should read at this location, with no "
                     "directions to an editor. A condition on what the evidence can establish is not a "
                     "condition on the actual state of the world. Do not turn a sufficient condition "
                     "into a necessary one."},
                    packet,
                    {"role": "user", "content": f"Edit target {location}\nOriginal: {claims[location]}\n"
                                                f"Checked defect: {finding['reason']}"},
                ],
            }
    if not jobs:
        raise ValueError("comparison supplied no independently graded material repairs")
    return jobs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "prior", "out"):
        cli.add_argument(f"--{name}", required=True, type=Path)
    cli.add_argument("--application-grades", type=Path,
                     help="independent response-bound observations grades for a single-target repair pilot")
    args = cli.parse_args()
    if args.application_grades is None:
        cases, baseline = prepare(args.prior)
    else:
        baseline = read(args.application_grades)
        cases = prepare_application_repairs(args.prior, baseline)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "study.json", {"prior": str(args.prior), "requests": cases, "schema": REPAIR_SCHEMA})
    save(args.out / "baseline-results.json", baseline)
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props})
        results = {}
        for case, row in cases.items():
            status = receipt(call, case, row["input"], reasoning=REASONING, completion=COMPLETION,
                             require_trace=False, schema=REPAIR_SCHEMA)
            text = final_text(args.out, case) if status["scorable"] else ""
            results[case] = parse_replacement(text, status, case, row["target"])
            save(args.out / "repair-comparison.json", results)


if __name__ == "__main__":
    main()
