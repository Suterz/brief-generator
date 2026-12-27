"""Bounded alternate local stack comparison on four unsealed lesson-first briefs."""
from argparse import ArgumentParser
import fcntl
import json
import os
from pathlib import Path
import time

from briefgen.contracts import digest, read, validate
from briefgen.reviewer_integrated import messages, schema_for
from briefgen.runtime import process_identity, sha
from scripts import research_q8_integrated as study
from scripts.diagnose_reasoning import schema_response_format, transact_request
from scripts.research_holistic import api, complete_capture, host_memory, preflight, sample_gpu, serving
from scripts.research_q8_diagnostic_ledger import first_write, safety


PANEL = "q8-1214-integrated-science-packet-lesson-24e947d"
INVENTORY = "18c52733795b191225479ac0a0a1961ed072497bbe5a6c0d8bfefcb5884f6638"
CASES = ("review-001", "review-004", "review-005", "review-008")
MODEL = "qwen38"
CONTEXT = 24576
LIMIT = 4096
SECONDS = 7200
TIMEOUT = 1800
IDENTITY = {
    "context_tokens": CONTEXT,
    "flags": ["-t", "8", "-ngl", "38", "--reasoning", "on", "--reasoning-format", "deepseek"],
    "model": MODEL,
    "revision": "04022f64f79dd60cc01a1916a0021683f6bf5a06",
    "runtime_sha256": "c038cff5c267047cbebaffae6f135f8d266396855ced0d38ffe4590eb2491522",
    "weights_sha256": "33adc1230e22c8b7acfc075e4fdb0f115ce3d396c1494f7b623dea4d672660d7",
}


def prepare(archive, reasoning_limit=None):
    panel = archive / PANEL / "panel"
    spec = read(panel / "experiment.json")
    inventory = spec["inventory"]
    if digest(inventory) != INVENTORY or inventory["config"]["panel"] != "science-packet-lesson":
        raise ValueError("different lesson-first reference")
    release = read(archive / "reports-1214" / PANEL / "workstation-release.json")
    if release["pin"] != INVENTORY or release["complete_sha256"] != digest(read(panel / "complete.json")):
        raise ValueError("reference execution not authenticated")
    root, manifest, _ = study.baseline(archive)
    order = CASES if reasoning_limit is None else ("review-001", "review-005")
    positions = [(inventory["sources"][k]["block"], inventory["sources"][k]["position"]) for k in order]
    jobs, requests = {}, {}
    for label, (ref, revision) in zip(order, study.originals(root, manifest, positions), strict=True):
        stored, = panel.glob(f"session-*/{label}.request-wire.json")
        old = read(stored)
        source = {**ref, "revision": revision.revision}
        schema = schema_for(revision, packet_evidence=True)
        if (source != inventory["sources"][label] or digest(old) != inventory["renders"][label]["request_sha256"]
                or old["messages"] != messages(revision, packet_evidence=True, lesson_first=True)
                or old["response_format"] != schema_response_format(schema)):
            raise ValueError("changed teaching, evidence, prompt or response contract")
        request = {**old, "temperature": 0, "max_tokens": LIMIT}
        jobs[label] = (request, schema, revision)
        requests[label] = {"source": source, "reference": digest(old), "request": digest(request)}
    plan = {"reference": INVENTORY, "profile": IDENTITY, "order": list(order), "requests": requests,
            "evidence_policy": "PacketEvidence/1", "completion_limit": LIMIT, "max_seconds": SECONDS,
            "call_timeout_seconds": TIMEOUT, "retries": 0, "api_usd": 0, "qualification_credit": 0}
    if reasoning_limit is not None:
        plan["profile"] = {**IDENTITY, "flags": [*IDENTITY["flags"], "--reasoning-budget", str(reasoning_limit)]}
        plan["reasoning_limit"] = reasoning_limit
    return plan, jobs


def checked_capture(out, label, request, schema, ready, profile=IDENTITY):
    receipt = read(out / f"{label}.json")
    if (read(out / f"{label}.input.json") != {"model": profile, "request": request}
            or read(out / f"{label}.request-wire.json") != request
            or ready["rendered_sha256"] != digest(ready["prompt"])
            or ready["rendered_tokens"] != len(ready["token_ids"])
            or not ready["prompt"].rstrip().endswith("<think>")
            or any(m["content"] not in ready["prompt"] for m in request["messages"])):
        raise ValueError("request or rendered input changed")
    wire = (out / f"{label}.request-wire.json").read_text()
    if receipt["fingerprint"] != digest({"model": profile, "ordered_request": wire}):
        raise ValueError("different captured request")
    raw_path = out / f"{label}.response.json"
    if not raw_path.is_file():
        if receipt["status"] != "runtime_error":
            raise ValueError("missing response")
        return {"execution": False, "status": receipt["status"], "seconds": receipt["wall_seconds"]}
    raw = read(raw_path)
    choice, = raw["choices"]
    final = choice["message"].get("content") or ""
    reasoning = choice["message"].get("reasoning_content") or ""
    if (receipt["usage"] != raw["usage"] or receipt["finish_reason"] != choice["finish_reason"]
            or receipt["final_chars"] != len(final) or receipt["reasoning_chars"] != len(reasoning)
            or receipt["server_truncated"] != bool(raw.get("truncated") or choice.get("truncated"))):
        raise ValueError("capture metadata disagrees with the raw response")
    if receipt["response_contract"] == "pass" and validate(schema, json.loads(final)) != receipt["parsed"]:
        raise ValueError("changed parsed response")
    cached = (raw["usage"].get("prompt_tokens_details") or {}).get("cached_tokens")
    timing_cached = raw.get("timings", {}).get("cache_n")
    execution = (complete_capture(receipt, ready, MODEL) and receipt["response_contract"] == "pass"
                 and (cached == 0 or timing_cached == 0) and not (cached or timing_cached))
    if execution and "--reasoning-budget" in profile["flags"]:
        limit = int(profile["flags"][profile["flags"].index("--reasoning-budget") + 1])
        execution = receipt["reasoning_tokens"] <= limit + 16
    return {"execution": execution, "status": receipt["status"], "seconds": receipt["wall_seconds"],
            "response_sha256": sha(raw_path), "final_sha256": digest(final), "raw_id": raw["id"],
            "contract": receipt["response_contract"], "prompt_tokens": receipt["usage"]["prompt_tokens"],
            "generated_tokens": receipt["usage"]["completion_tokens"], "reasoning_tokens": receipt["reasoning_tokens"]}


def audit(out, plan, jobs):
    profile = plan["profile"]
    if read(out / "experiment.json") != plan or read(out / "runtime.json")["model"] != profile:
        raise ValueError("unexpected alternate workload or serving identity")
    after = out / "weights-after.json"
    if plan.get("reasoning_limit") is not None or after.exists():
        expected = profile["weights_sha256"]
        if read(after) != {"sha256": expected, "expected": expected}:
            raise ValueError("post-inference weight verification does not match")
    rows = {}
    for label, (request, schema, _) in jobs.items():
        ready = read(out / f"{label}.preflight.json")
        rows[label] = checked_capture(out, label, request, schema, ready, profile)
    ids = [r["raw_id"] for r in rows.values() if "raw_id" in r]
    if len(ids) != len(set(ids)):
        raise ValueError("reused response")
    return {"experiment": digest(plan), "records": rows, "qualification_credit": 0}


def reserve(archive, out, plan, recover_startup):
    reservation = archive / f"alternate-packet-{digest(plan)}.reserved"
    if recover_startup is None:
        with reservation.open("x") as stream:
            print(out.parent.name, file=stream)
        return
    if (Path(recover_startup).name != recover_startup or recover_startup == out.parent.name
            or reservation.read_text() != recover_startup + "\n"):
        raise ValueError("recovery must identify the reserved predecessor")
    prior = archive / recover_startup
    panel = prior / "panel"
    launch = read(prior / "launch.json")
    log = prior / "run.log"
    if (read(panel / "experiment.json") != plan or (prior / "exit-code").read_text().strip() != "1"
            or read(prior / "ended.json")["code"] != 1 or process_identity(launch["pid"]) == launch["identity"]
            or {p.name for p in panel.iterdir()} != {"experiment.json", "safety.jsonl"}
            or "ValueError: Qwen3.8 Q8 does not match its pinned download receipt" not in log.read_text()):
        raise ValueError("only the failed weight preflight with zero calls can be recovered")
    marker = reservation.with_suffix(".startup-recovery.json")
    first_write(marker, {"experiment": digest(plan), "prior": recover_startup, "run": out.parent.name,
                         "failed_log_sha256": sha(log), "failed_launch_sha256": sha(prior / "launch.json"),
                         "prior_model_calls": 0})


def run(root, out, plan, jobs, recover_startup=None):
    archive = root / "reviewer-v8"
    if out.name != "panel" or out.parent.parent != archive:
        raise ValueError("use a new workstation supervisor directory")
    out.mkdir()
    with (archive / "integrated.lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        reserve(archive, out, plan, recover_startup)
        first_write(out / "experiment.json", plan)
        started = time.monotonic()
        profile = plan["profile"]
        with safety(root, out / "safety.jsonl", SECONDS), serving(
                MODEL, root, out, CONTEXT, qwen38_reasoning_budget=plan.get("reasoning_limit")) as call:
            props = api(call.endpoint, "/props")
            if (call.identity != profile or props["total_slots"] != 1
                    or props["default_generation_settings"]["n_ctx"] != CONTEXT):
                raise ValueError("different runtime, weights, context or slot count")
            process = process_identity(call.runtime_pid)
            first_write(out / "runtime.json", {"model": call.identity, "props": props,
                                              "pid": call.runtime_pid, "process": process})
            with sample_gpu(out), host_memory(out, call.runtime_pid):
                for label, (request, schema, _) in jobs.items():
                    ready = preflight(call, MODEL, request["messages"], CONTEXT, completion_limit=LIMIT,
                                      response_format=request["response_format"], retain_render=True, preserve_order=True)
                    first_write(out / f"{label}.preflight.json", ready)
                    transact_request(call, label, request, schema, timeout_seconds=TIMEOUT, preserve_order=True)
                    row = checked_capture(out, label, request, schema, ready, profile)
                    print(label, row["status"], row["execution"], round(row["seconds"], 3), flush=True)
                    if process_identity(call.runtime_pid) != process:
                        raise ValueError("serving process changed")
            weights_after = sha(call.weights)
            first_write(out / "weights-after.json", {"sha256": weights_after, "expected": profile["weights_sha256"]})
            if weights_after != profile["weights_sha256"]:
                raise ValueError("Qwen weights failed verification after inference")
        if process_identity(call.runtime_pid) == process or time.monotonic() - started > SECONDS:
            raise ValueError("serving process did not release within budget")
        first_write(out / "complete.json", audit(out, plan, jobs))


def main():
    parser = ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--root", type=Path)
    source.add_argument("--archive", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--reasoning-limit", type=int, choices=(2048,))
    parser.add_argument("--recover-startup")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path)
    mode.add_argument("--audit", type=Path)
    args = parser.parse_args()
    archive = args.archive or args.root / "reviewer-v8"
    plan, jobs = prepare(archive, args.reasoning_limit)
    pin = digest(plan)
    print(pin, plan["requests"], flush=True)
    if (args.out or args.audit or args.pin) and pin != args.pin:
        parser.error("requires the frozen comparison pin")
    if args.out:
        if not args.root:
            parser.error("live inference requires the workstation root")
        run(args.root, args.out, plan, jobs, args.recover_startup)
    elif args.audit:
        result = audit(args.audit, plan, jobs)
        if read(args.audit / "complete.json") != result:
            raise ValueError("alternate receipts did not reproduce")
        print(digest(result), result["records"])


if __name__ == "__main__":
    os.umask(0o077)
    main()
