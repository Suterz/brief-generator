"""Reconcile the frozen offline studies with the call journal, sensors, slot logs and time budget."""
import argparse
from collections import Counter
import csv
from dataclasses import asdict
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path

from analysis import diagnostic_continuation as stopped
from analysis import diagnostic_tail as tail
from analysis.diagnostic_grades import PIN, REVISION, inventory, materials, store
from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts.research_q8_diagnostic_baseline import REPORT
from scripts.research_q8_diagnostic_inventory import BLOCKS, LIMITS, SHARDS
from scripts.research_q8_diagnostic_ledger import Budget, hazard
from scripts.research_q8_metrics import interval, memory, samples, summarize, transaction
from scripts.research_q8_qualification import reference
from scripts.research_q8_selection import fresh
from scripts.research_q8_telemetry import server_tasks


# Immutable failure charges for these individual reservations only. They contain
# the original request, previous head, release proof and all available readings.
INCIDENTS = {
    stopped.ORIGINAL: (stopped, 0, "89cf6102c5bb73fd0961b84be97886859dba4412c4a3666e790f9bc1e7da5b36"),
    stopped.RESUME: (tail, stopped.POSITION, "17c7ea67ee0e97813c6e29f36bb7b4dc2bf2880a0211cf9f10f7771e2f400d5e"),
}


def iso(epoch):
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="milliseconds")


def store_text(path, text, write):
    if path.exists() or not write:
        if path.read_bytes() != text.encode():
            raise ValueError(f"stored report differs: {path}")
    else:
        with path.open("xb") as stream:
            stream.write(text.encode())


def csv_text(rows):
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def safety_summary(path, seal, pid, *, interrupted=False):
    if sha(path) != seal["sha256"]:
        raise ValueError("safety log changed")
    samples = [json.loads(line) for line in path.read_text().splitlines()]
    if not samples or len(samples) != seal["samples"]:
        raise ValueError("missing safety readings")
    start, end = samples[0], samples[-1]
    if interrupted:
        stopped.verify_stop(samples, pid)
        if seal.get("hazard") != end["hazard"]:
            raise ValueError("unreported terminal hazard")
    elif any(row["hazard"] or hazard(row, start) or row.get("pid", pid) != pid for row in samples):
        raise ValueError("unsafe or unidentified server in the monitor record")
    gaps = [right["epoch"] - left["epoch"] for left, right in zip(samples, samples[1:])]
    if any(gap < 0 for gap in gaps):
        raise ValueError("nonchronological safety readings")
    return {**seal, "from": iso(start["epoch"]), "through": iso(end["epoch"]),
            "max_sample_gap_seconds": round(max(gaps, default=0), 3),
            "min_gpu_free_mib": min(s["total_mib"] - s["used_mib"] for s in samples),
            "peak_process_high_water_gib": max(s.get("VmHWM", 0) for s in samples) / 2**20,
            "host_start_swap_gib": (start["SwapTotal"] - start["SwapFree"]) / 2**20,
            "host_peak_swap_gib": max(s["SwapTotal"] - s["SwapFree"] for s in samples) / 2**20,
            "max_additional_host_swap_gib": (start["SwapFree"] - min(s["SwapFree"] for s in samples)) / 2**20,
            "swap_in_pages": end["pswpin"] - start["pswpin"], "swap_out_pages": end["pswpout"] - start["pswpout"],
            "oom_kills": end["oom_kill"] - start["oom_kill"]}


def attributable(study):
    """Every generated call belongs to exactly one original, copy or writer."""
    calls = {}
    for name, record in study["records"].items():
        for role, call in record["calls"].items():
            label = name.replace("/", ".") + "." + role
            if label in calls:
                raise ValueError("double-counted response")
            kind = "writer" if role not in record["roles"] else "copy" if name.startswith("citation-") else "primary"
            calls[label] = (name, role, kind, {k: v for k, v in call.items() if k != "final"})
    if calls.keys() != set(study["order"]) or len(study["order"]) != len(calls):
        raise ValueError("unassigned or repeated attempt")
    return calls


def reconcile(event, expected, meter, audit, budget):
    """Rebuild each reservation and charge; include non-scorable first answers in full."""
    before = asdict(budget)
    if (event["attempt"] != {**expected, "before": before} or event["api_usd"] != 0
            or event["files"] != meter["artifacts"] or event["audit"] != audit
            or any(event[k] != meter[k] for k in ("wall_seconds", "prompt_tokens", "generated_tokens", "reasoning_tokens"))
            or audit["execution"] != meter["execution_verified"] or meter["cached_tokens"]
            or meter["request_sha256"] != audit["request_sha256"]
            or meter["token_ids_sha256"] != audit["upstream_ids_sha256"]):
        raise ValueError(f"{expected['label']}: changed charge, identity, execution or files")
    budget.settle(event)
    return {"previous": before["head"], "receipt": budget.head}


def reconcile_stop(folder, event, expected, meter, audit, budget):
    """Validate one specific canceled attempt, keeping the model receipt absent."""
    before = asdict(budget)
    if expected["run"] not in INCIDENTS:
        raise ValueError("unexpected interrupted worker")
    incident, _, charge = INCIDENTS[expected["run"]]
    if (digest(event) != charge or expected["label"] != incident.STOP or expected["position"] != incident.POSITION
            or expected["block"] != incident.BLOCK or folder.parent.parent.name != expected["run"]
            or event["attempt"] != {**expected, "before": before} or event["audit"] != audit
            or audit["execution"] or audit["raw_id"] is not None or audit["response_sha256"] is not None
            or transaction(folder, incident.STOP, [], []) != meter or meter["artifacts"] != event["files"]
            or (folder / f"{incident.POSITION:03}.receipt.json").exists()):
        raise ValueError("unverified interruption, changed charge or invented answer")
    detail = event["interruption"]
    start, end = detail["earliest_start"], detail["confirmed_absent_by"]
    gpu, host = samples(folder)
    if (memory(interval(gpu, start, end), interval(host, start, end)) != detail["memory_within_bound"]
            or event["wall_seconds"] != end - start or detail["returned_usage"] is not None):
        raise ValueError("incorrect bounds for the failed attempt")
    budget.settle(event)
    return {"previous": before["head"], "receipt": None, "failure_charge": budget.head,
            "failure_upper_seconds": end - start, "earliest_start_utc": iso(start),
            "safety_stop_utc": iso(detail["stop_observed"]), "confirmed_absent_by_utc": iso(end),
            "cause": detail["reason"], "submitted_prompt_tokens": detail["submitted_tokens"],
            "last_logged_prompt_progress": detail["last_logged_prompt_progress"],
            "last_logged_generation_progress": detail.get("last_logged_generation_progress")}


def call_row(event, meter, name, role, kind, chain):
    entry, audit = event["attempt"], event["audit"]
    failure = event.get("interruption")
    details = {} if failure else audit["completion_counts"]
    observed = failure["memory_within_bound"] if failure else meter["memory"]
    return {"block": entry["block"], "position": entry["position"], "worker": entry["run"], "case": name,
            "role": role, "kind": kind, "label": entry["label"], "start_utc": None if failure else iso(meter["started"]),
            "end_utc": None if failure else iso(meter["ended"]), "seed": meter["seed"], "temperature": meter["temperature"],
            "execution": audit["execution"], "contract": audit["contract"], "status": audit["status"],
            "finish": meter["finish_reason"], "truncated": meter["server_truncated"],
            "reasoning_state": None if failure else audit["reasoning_state"], "reasoning_basis": meter["reasoning_basis"],
            **{k: meter[k] for k in ("wall_seconds", "prompt_ms", "generation_ms", "reserved_headroom",
                                      "prompt_tokens", "generated_tokens", "reasoning_tokens")},
            "retokenized_final": details.get("final"), "retokenized_reasoning": details.get("reasoning"),
            "framing": details.get("framing"), "reencoding_difference": details.get("difference"),
            **observed, "api_usd": event["api_usd"], **chain,
            **{k: audit[k] for k in ("raw_id", "request_sha256", "rendered_sha256", "token_ids_sha256",
                                      "response_sha256", "final_sha256", "reasoning_sha256")}}


def account_block(archive, study, manifest, budget, sessions, ids):
    name = study["config"]["block"]
    expected = manifest["blocks"][name]
    totals = study["measurements"]
    calls = attributable(study)
    ordered, measurements, segments = [], [], []
    before = asdict(budget)
    for segment in study["segments"]:
        run, session, logs = segment["run"], segment["session"], segment["measurements"]
        folder = archive / run / "panel" / name
        batch = [calls[l][3] for l in segment["order"]]
        failure = segment.get("failed_attempt")
        interrupted = run in INCIDENTS and name == stopped.BLOCK
        if interrupted != bool(failure):
            raise ValueError("unexpected or absent interruption")
        new = fresh(sessions, ids, session, batch)
        if (len(new) != len(batch) - int(interrupted) or session["model_sha256"] != sessions[-1]["model_sha256"]
                or segment["mapping"]["snapshots_sha256"] != SHARDS or logs["api_usd"] != 0
                or logs["revision"] != REVISION):
            raise ValueError("missing completion or changed model, budget or checkout")
        ids.update(new)
        sessions.append(session)
        if interrupted:
            incident, offset, _ = INCIDENTS[run]
            proof = incident.incident(archive)
            start = logs["requests"][segment["order"][-2]]["ended"]
            if (len(ordered) != offset or segment["order"] != expected["order"][offset:incident.POSITION]
                    or segment["recovered"] or session["end"] != proof["check_ended"]
                    or session["release_sha256"] != incident.RELEASE
                    or failure["interruption"]["earliest_start"] != start):
                raise ValueError("changed incident chronology")
            tasks = incident.slot_evidence(folder, logs, start)
        else:
            tasks = server_tasks(folder / "model.log", logs["requests"], logs["session_sha256"]["model.log"])
        if (tasks != logs["server_tasks"] or tasks["issues"] != ([incident.ISSUE] if interrupted else [])
                or tasks["released"] != len(new)):
            raise ValueError("unreconciled slot log")
        sensors = safety_summary(folder.parent / (name + ".safety.jsonl"), logs["safety"], session["pid"],
                                 interrupted=interrupted)
        recovered = {event["attempt"]["label"]: event for event in segment["recovered"]}
        for label in segment["order"]:
            i = len(ordered)
            case, role, kind, audit = calls[label]
            meter = logs["requests"][label]
            path = folder / f"{i + 1:03}.receipt.json"
            canceled = interrupted and label == incident.STOP
            event = failure if canceled else read(path) if path.is_file() else recovered.pop(label)
            reserved = {"run": run, "block": name, "position": i + 1, "label": label,
                        "kind": "primary" if kind == "primary" else "conditional",
                        "request_sha256": audit["request_sha256"]}
            if (study["order"][i] != label or event["attempt"] != read(folder / f"{i + 1:03}.attempt.json")
                    or meter != totals["requests"][label] or (label in expected["renders"]) != (kind == "primary")):
                raise ValueError("out-of-order call, altered reservation or incorrect role")
            chain = (reconcile_stop(folder, event, reserved, meter, audit, budget) if canceled
                     else reconcile(event, reserved, meter, audit, budget))
            measurements.append(meter)
            ordered.append(call_row(event, meter, case, role, kind, chain))
        budget.close(session)
        if recovered or asdict(budget) != segment["budget_after"]:
            raise ValueError("replayed segment differs from the worker ledger")
        segments.append({"run": run, "session": session, "mapping_sha256": digest(segment["mapping"]),
                         "startup_seconds": logs["load_seconds"], "elapsed_seconds": session["end"] - session["start"],
                         "server_tasks": tasks, "server_memory": logs["server_memory"], "sensors": sensors,
                          "recovered": len(segment["recovered"])})
        if failure:
            segments[-1]["failed_attempt"] = failure
        elif name == stopped.BLOCK:
            expected_run = tail.name_for(len(segments) - 1)
            if (run != expected_run or segment["recovered"]
                    or read(folder.parent / "campaign.json")["checkpoint"] != tail.CHECKPOINT):
                raise ValueError("unrecognized historical checkpoint")
            if len(ordered) < len(study["order"]):
                checkpoint = read(folder.parent / "checkpoint.json")
                if checkpoint != {"next": study["order"][len(ordered)], "next_position": len(ordered) + 1,
                                  "budget": asdict(budget), "segment_sha256": digest(segment),
                                  "policy": tail.CHECKPOINT}:
                    raise ValueError("unexpected checkpoint, budget or next request")
                segments[-1]["checkpoint"] = checkpoint
    primary = [r for r in ordered if r["kind"] == "primary"]
    if ([r["label"] for r in primary] != expected["order"]
            or sum(r.get("submitted_prompt_tokens", r["prompt_tokens"]) for r in primary)
            != expected["prompt_tokens"] or summarize(measurements) != totals["summary"]
            or asdict(budget) != read(archive / segments[-1]["run"] / (name + ".complete.json"))["budget"]):
        raise ValueError("incorrect primary denominator, totals or budget")
    groups = {s: summarize([m for m, r in zip(measurements, ordered, strict=True) if r["kind"] == s])
              for s in sorted({r["kind"] for r in ordered})}
    return ({"study_sha256": digest(study), "block": name, "before": before, "after": asdict(budget),
             "remaining_seconds": budget.remaining(), "segments": segments, "groups": groups,
             "totals": totals["summary"], "calls_sha256": digest(ordered),
             "completion_differences": {r["label"]: r["reencoding_difference"] for r in ordered
                                        if r["reencoding_difference"]}}, ordered, measurements)


def resource_totals(segments):
    safety = [row["sensors"] for row in segments]
    memory = [row["server_memory"] for row in segments]
    result = {
        "servers": len(segments), "startup_seconds": sum(s["startup_seconds"] for s in segments),
        "loads_and_calls_seconds": sum(s["elapsed_seconds"] for s in segments),
        "slot_log": {k: sum(s["server_tasks"][k] for s in segments) for k in
                     ("launches", "timed", "released", "truncated", "timed_eval_seconds")},
        "safety_samples": sum(s["samples"] for s in safety),
        "host_samples": sum(m["host_samples"] for m in memory), "gpu_samples": sum(m["gpu_samples"] for m in memory),
        "peak_rss_gib": max(s["peak_rss_gib"] for s in safety + memory),
        "peak_pss_gib": max((m["peak_pss_gib"] for m in memory if m["peak_pss_gib"] is not None), default=None),
        "peak_high_water_gib": max(s["peak_process_high_water_gib"] for s in safety),
        "min_available_gib": min(min(s["min_available_gib"] for s in safety),
                                 min(m["min_host_available_gib"] for m in memory)),
        "peak_vram_mib": max(s["peak_vram_mib"] for s in safety + memory),
        "min_gpu_free_mib": min(s["min_gpu_free_mib"] for s in safety),
        "max_temperature_c": max(s["max_temperature_c"] for s in safety),
        "min_free_disk_gib": min(s["min_free_bytes"] for s in safety) / 2**30,
        "peak_process_swap_gib": max(s["peak_process_swap_gib"] for s in safety + memory),
        "peak_host_swap_gib": max(max(s["host_peak_swap_gib"] for s in safety),
                                  max(m["peak_host_swap_gib"] for m in memory)),
        "max_additional_host_swap_gib": max(s["max_additional_host_swap_gib"] for s in safety),
        **{k: sum(s[k] for s in safety) for k in ("swap_in_pages", "swap_out_pages", "oom_kills")},
    }
    for segment in segments:
        if event := segment.get("failed_attempt"):
            result.setdefault("interruptions", []).append({
                "worker": segment["run"], "label": event["attempt"]["label"], "position": event["attempt"]["position"],
                "charge_sha256": digest(event), "upper_seconds": event["wall_seconds"], **event["interruption"]})
    return result


def reconcile_campaign(archive, *, through=None, write=False):
    manifest = inventory(archive)
    root = archive / "reports-1214" / REPORT
    prior = reference(archive)
    sessions, ids = list(prior["sessions"]), set(prior["raw_ids"])
    budget = Budget(PIN)
    blocks, calls, meters, segments = {}, [], [], []
    for block in BLOCKS:
        study, _, _ = materials(archive, block, manifest)
        ledger, rows, usage = account_block(archive, study, manifest, budget, sessions, ids)
        ledger["resources"] = resource_totals(ledger["segments"])
        store(root / block / "accounting.json", ledger, write)
        store_text(root / block / "calls.csv", csv_text(rows), write)
        calls.extend(rows)
        meters.extend(usage)
        segments.extend(ledger["segments"])
        blocks[block] = ledger
        if through == block:
            return ledger
    workers = list(dict.fromkeys(s["run"] for s in segments))
    finish = read(archive / workers[-1] / "panel/complete.json")
    generated = sum(c["raw_id"] is not None for c in calls)
    stops = {c["worker"]: c["failure_charge"] for c in calls if "failure_charge" in c}
    if (finish["pin"] != PIN or finish["budget"] != asdict(budget) or finish["qualification_credit"]
            or finish["workers"] != workers or budget.primary != LIMITS["primary"]
            or budget.remaining() < 0 or budget.conditional > LIMITS["conditional"] or budget.api_usd
            or finish["studies"] != {b: row["study_sha256"] for b, row in blocks.items()}
            or len(ids) != len(prior["raw_ids"]) + generated
            or stops != {k: v[2] for k, v in INCIDENTS.items()} or generated + len(stops) != len(calls)):
        raise ValueError("inconsistent final campaign accounting")
    result = {"campaign": finish, "limits": LIMITS, "remaining_seconds": budget.remaining(),
              "accounting_sha256": {n: digest(b) for n, b in blocks.items()}, "calls_sha256": digest(calls),
              "attempts": dict(Counter(r["kind"] for r in calls)), "totals": summarize(meters),
              "fresh_ids": generated, "excluded_prior_ids": len(prior["raw_ids"]), "resources": resource_totals(segments)}
    store(root / "accounting.json", result, write)
    store_text(root / "calls.csv", csv_text(calls), write)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--through", choices=BLOCKS)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = reconcile_campaign(args.archive, through=args.through, write=args.write)
    print(digest(result), result["totals"], result["resources"])


if __name__ == "__main__":
    main()
