"""Replay a frozen task-based Astra reference on DeepSeek Q8."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read, save
from briefgen.educational_quality import active_ref
from scripts.research_benchmark_scope import check_active_request
from scripts.diagnose_reasoning import schema_response_format
from scripts.research_decomposition_retry import APPLICATION_FALLBACK
from scripts.research_holistic import (
    api, complete_capture, host_memory, preflight, sample_gpu, serving, transact, utilization,
)
from scripts.research_passage_objections import apply_decisions, classify, prepare
from scripts.research_task_anchors import strip_targets
from scripts.research_task_architecture import joined, parse_task


CONTEXT, REASONING, COMPLETION = 24576, 10000, 11800


def receipt(call, label, messages, *, reasoning=REASONING, completion=COMPLETION, require_trace=True, schema=None,
            expected_render=None, preserve_order=False):
    check_active_request(messages)
    response_format = schema_response_format(schema) if schema is not None else None
    try:
        ready = preflight(call, "deepseek-q8", messages, CONTEXT, completion_limit=completion,
                          reasoning_effort="low", response_format=response_format,
                          retain_render=expected_render is not None or preserve_order, preserve_order=preserve_order)
        if expected_render is not None and any(ready[key] != value for key, value in expected_render.items()):
            raise ValueError("archived prompt or reservation differs from preflight")
    except (ValueError, RuntimeError, OSError) as error:
        result = {"status": "preflight_failure", "scorable": False, "error": str(error),
                  "reasoning_state": "native-preflight-not-verified"}
    else:
        save(call.out / f"{label}.preflight.json", ready)
        result = transact(call, label, messages, schema, limit=completion, cache_prompt=False, temperature=1.0,
                          timeout_seconds=4200, preserve_order=preserve_order)
        count = result.get("reasoning_tokens")
        state = ("not-reported" if count is None else "zero-reported" if count == 0 else
                 "cap-or-near-cap" if count >= reasoning - 16 else "reported")
        result.update(scorable=complete_capture(result, ready, "deepseek-q8", reasoning_budget=reasoning,
                                                require_trace=require_trace),
                      native_reasoning_rendered=True, reasoning_state=state,
                      utilization=utilization(result, ready, reasoning))
    save(call.out / f"{label}.verification.json", result)
    print(call.out.name, label, result["status"], result["scorable"], flush=True)
    return result


def final_text(directory, label):
    raw = read(directory / f"{label}.response.json")
    return (raw["choices"][0]["message"]["content"] or "").strip()


def task_row(role, status, text, packet, *, anchored=False, presentation=False, retain_overlaps=False,
             combined_check_text=False):
    result = {"verified": False, "status": status["status"], "findings": []}
    if not status["scorable"]:
        return result
    try:
        targets = {}
        if anchored:
            text, targets = strip_targets(text, packet)
        result.update(parse_task(text, packet, role, candidate=True, presentation_quotes=True,
                                 presentation=presentation, retain_overlaps=retain_overlaps,
                                 combined_check_text=combined_check_text),
                      exact_targets=targets)
    except (ValueError, KeyError) as error:
        result["protocol_error"] = str(error)
    return result


def historical(call, out, requests, key, assignment, *, adapter=None, parser=None, allow_closure=True,
               capture=receipt, adjudicator=None):
    out.mkdir()
    call.out = out
    save(out / "requests.json", requests)
    save(out / "grading-key.json", key)
    statuses, tasks = {}, {}
    for case, roles in assignment.items():
        tasks[case] = {}
        for role in roles:
            label = f"{case}.{role}"
            messages = requests[label]["input"]
            packet = json.loads(messages[1]["content"])
            kwargs = {"schema": requests[label]["schema"]} if "schema" in requests[label] else {}
            status = capture(call, label, adapter(role, messages) if adapter else messages, **kwargs)
            statuses[label] = status
            text = final_text(out, label) if status["scorable"] else ""
            tasks[case][role] = (parser(role, status, text, packet) if parser else
                                 task_row(role, status, text, packet))
    save(out / "task-results.json", {case: joined(rows) for case, rows in tasks.items()})
    if not allow_closure:
        (adjudicator or adjudicate)(call, out, out, out, capture=capture)
        return
    recover = out / "application-closure"
    recover.mkdir()
    call.out = recover
    for label, status in statuses.items():
        case, role = label.rsplit(".", 1)
        if (role != "applications" or status["scorable"] or status.get("reasoning_tokens") != 0
                or status.get("finish_reason") != "stop" or not status.get("final_chars")):
            continue
        system, user = requests[label]["input"]
        retried = receipt(call, label, [{**system, "content": system["content"] + APPLICATION_FALLBACK}, user])
        text = final_text(recover, label) if retried["scorable"] else ""
        tasks[case][role] = task_row(role, retried, text, json.loads(user["content"]))
    after_closure = out / "after-closure"
    after_closure.mkdir()
    save(after_closure / "grading-key.json", key)
    save(after_closure / "requests.json", requests)
    save(after_closure / "task-results.json", {case: joined(rows) for case, rows in tasks.items()})
    adjudicate(call, out, after_closure, out)


def adjudicate(call, out, prior, packet_source, *, capture=receipt):
    jobs, candidates, results = prepare(prior, typed_actions=True, recorded_overlap=True, packet_source=packet_source)
    adjudication = out / "adjudication"
    adjudication.mkdir()
    call.out = adjudication
    save(adjudication / "candidates.json", candidates)
    save(adjudication / "requests.json", jobs)
    for case, payload in jobs.items():
        status = capture(call, case, payload["input"])
        row = results[case]
        verdict = {"verified": False, "findings": [], "status": status["status"]}
        if status["scorable"]:
            try:
                checks = classify(final_text(adjudication, case), candidates[case], typed_actions=True)
            except ValueError as error:
                verdict["protocol_error"] = str(error)
            else:
                verdict.update(verified=True, dispositions=checks)
                apply_decisions(row, candidates[case], checks, verdict)
        row["tasks"]["objection_check"] = verdict
        results[case] = joined(row["tasks"])
    save(out / "final-results.json", results)


def split_case_output(text, case_ids, *, presentation=False):
    groups = {case: [] for case in case_ids}
    records = {"CHECK", "TARGET", "RESULT", "CLEAR", "MATERIAL", "CITATION", "WITHHOLD",
               "CONTRADICTED", "COVERED_ELSEWHERE", "DEFER_BINDING", "EDIT"}
    for line in text.splitlines():
        if presentation and not line.strip():
            continue
        first, entry = line.split("|", 1)
        if presentation and first in records:
            case, payload = entry.split("|", 1)
            entry = first + "|" + payload
        else:
            case = first
        if presentation and case not in groups and case.startswith("CASE "):
            case = case.removeprefix("CASE ")
        groups[case].append(entry)
    return groups


def compact(call, out, requests, key, assignment, *, adapter=None, parser=None, capture=receipt):
    out.mkdir()
    call.out = out
    save(out / "requests.json", requests)
    save(out / "grading-key.json", key)
    cases = {case: {spec["role"]: {"verified": False, "findings": [], "status": "pending"}
                    for spec in assignment.values() if case in spec["cases"]} for case in key}
    isolated = {}
    for label, spec in assignment.items():
        messages = requests[label]["input"]
        role, ordered = spec["role"], spec["cases"]
        packets = {case: json.loads(messages[2 * i + 2]["content"]) for i, case in enumerate(ordered)}
        if any(messages[2 * i + 1]["content"] != f"Case ID: {case}" for i, case in enumerate(ordered)):
            raise ValueError("batch packet order changed")
        for i, case in enumerate(ordered):
            request = {"input": [messages[0], messages[2 * i + 2]]}
            if case in isolated and isolated[case]["input"][1] != request["input"][1]:
                raise ValueError("different roles received different complete brief packets")
            isolated[case] = request
        status = capture(call, label, adapter(role, messages) if adapter else messages)
        grouped = {case: [] for case in ordered}
        try:
            if status["scorable"]:
                grouped = split_case_output(final_text(out, label), ordered, presentation=bool(parser))
        except (KeyError, ValueError) as error:
            status = {**status, "scorable": False, "protocol_error": str(error)}
        for case in ordered:
            text = "\n".join(grouped[case])
            row = (parser(role, status, text, packets[case]) if parser else
                   task_row(role, status, text, packets[case], anchored=role == "explanations"))
            if "protocol_error" in status:
                row["protocol_error"] = status["protocol_error"]
            cases[case][role] = row
        save(out / "task-results.json", {case: joined(rows) for case, rows in cases.items()})
    packet_source = out / "isolated-packets"
    packet_source.mkdir()
    save(packet_source / "grading-key.json", key)
    save(packet_source / "requests.json", {f"{case}.packet": request for case, request in isolated.items()})
    adjudicate(call, out, out, packet_source, capture=capture)


def checked_reference(root, decision, suite):
    record = decision[suite]
    source = root / record["path"]
    values = [read(source / f"{name}.json") for name in ("requests", "grading-key", record["assignment"])]
    if [digest(value) for value in values] != record["sha256"]:
        raise ValueError("frozen Astra inputs, grades or invocation assignment differ")
    if suite == "history":
        requests, key, assignment = values
        key = {k: ref for k, ref in key.items() if active_ref(ref)}
        return [{label: job for label, job in requests.items() if label.rsplit(".", 1)[0] in key},
                key, {case: assignment[case] for case in key}]
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "reference", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    decision = read(args.reference)
    if decision["status"] != "bounded-task-reference" or decision["target"] != "deepseek-q8":
        raise ValueError("requires an approved bounded research reference")
    inputs = {suite: checked_reference(args.root, decision, suite) for suite in ("history", "compact")}
    if (len(inputs["history"][1]), len(inputs["compact"][1])) != (2, 8):
        raise ValueError("reference does not contain the active 10-case panel")
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "reference.json", decision)
    with serving("deepseek-q8", args.root, args.out, CONTEXT, reasoning_budget=REASONING,
                 reasoning_effort="low") as call, sample_gpu(args.out), host_memory(args.out, call.runtime_pid):
        props = api(call.endpoint, "/props")
        if (props["total_slots"], props["default_generation_settings"]["n_ctx"]) != (1, CONTEXT):
            raise ValueError("unexpected Q8 context or slot count")
        save(args.out / "runtime.json", {"model": call.identity, "props": props, "completion": COMPLETION})
        historical(call, args.out / "history", *inputs["history"])
        compact(call, args.out / "compact", *inputs["compact"])


if __name__ == "__main__":
    main()
