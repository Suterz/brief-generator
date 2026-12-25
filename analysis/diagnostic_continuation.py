"""Account for the documented historical cancellation and run only the unattempted suffix.

Use the clean 220b44f checkout. This separate entry point handles one immutable incident.
No original artifact is written, no model receipt is inferred, and no safety event is cleared.
"""
import argparse
from dataclasses import asdict
import fcntl
import json
import os
from pathlib import Path
import subprocess

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import process_identity, sha
from scripts import research_q8_diagnostic_baseline as base
from scripts.research_q8_capture import body, check_render
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import hazard, resources
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_metrics import interval, memory, samples


PIN = "bbcd90f1736d3b8f0fda911553b3d8d99768c7e18e081a38b06c3132442b468d"
REVISION = "220b44fba513a96f504659c6b66f669e5cd633cc"
ORIGINAL = base.PREFIX + REVISION[:7]
RESUME = base.PREFIX + "resume-1-" + REVISION[:7]
MODULE = "analysis.diagnostic_continuation"
RAW = "e0831f00cc803c4c3f03f5f0bc5aa64393f16e0c9bab860ad570db0b32f7ac5b"
RELEASE = "14390186ffd0999f80a5cf9e71cd41e16ffa34d0bd8dd63c504c3734b3d16114"
STOP = "brief-13.recorded_facts"
NEXT = "brief-13.explanations"
POSITION = 38
ISSUE = "task 117414: missing timing or release"
BLOCK = "historical"


def incident(archive):
    """Both hosts preserved the entire worker and the later independent lease check."""
    root = archive / ORIGINAL
    path = archive / "reports-1214" / base.REPORT / BLOCK / "interruption-release.json"
    if (digest(index_files(root)) != RAW or sha(path) != RELEASE
            or (root / "exit-code").read_text().strip() != "1"):
        raise ValueError("missing or changed incident archive")
    proof = read(path)
    finish = read(root / "panel/historical/finished.json")
    launch = read(root / "launch.json")
    if (finish["completed"] or proof["run"] != ORIGINAL or proof["revision"] != REVISION
            or launch["revision"] != REVISION or proof["owner"]["process_identity"] != finish["process"]
            or proof["boot"] != launch["identity"][0] or proof["compute_processes"]
            or proof["absent"] != [launch["pid"], proof["owner"]["parent_pid"], finish["pid"]]
            or proof["locks_free"] != ["diagnostic-v3.lock", "qualification-worker.lock", "gpu.lock"]
            or not finish["end_epoch"] <= read(root / "ended.json")["epoch"] <= proof["check_started"]
            or "StopCampaign: excess swap" not in (root / "run.log").read_text()):
        raise ValueError("unconfirmed worker stop")
    return proof


def verify_stop(rows, pid):
    """Only the final observation may trip a limit. Require the actual process swap event."""
    if (not rows or any(r.get("pid", pid) != pid or r["hazard"] != hazard(r, rows[0]) for r in rows)
            or any(r["hazard"] for r in rows[:-1]) or rows[-1]["hazard"] != "excess swap"
            or rows[-1].get("VmSwap", 0) <= 2**20 or rows[-1].get("pid") != pid
            or any(r["epoch"] <= l["epoch"] for l, r in zip(rows, rows[1:]))):
        raise ValueError("unattributed or different safety event")


def slot_evidence(folder, logs, start):
    # Order the untimed launch last for comparison only. Its meter has no start timestamp.
    requests = logs["requests"]
    path = folder / "model.log"
    ordered = {**requests, STOP: {**requests[STOP], "started": start}}
    tasks = base.server_tasks(path, ordered, logs["session_sha256"]["model.log"])
    tail = path.read_text().split("task 117414 | processing task, is_child = 0")
    if (tasks["issues"] != [ISSUE] or tasks["launches"] != POSITION or tasks["truncated"]
            or tasks["timed"] != POSITION - 1 or tasks["released"] != POSITION - 1 or len(tail) != 2
            or "task 117414 | prompt processing, n_tokens =   3994, progress = 0.49" not in tail[1]
            or "cancel task, id_task = 117414" not in tail[1] or "n_gen =" in tail[1]
            or "survived SIGKILL" not in tail[1]):
        raise ValueError("uncertain server dispatch, cancellation or completion")
    return tasks


def failed_charge(folder, entry, request, model, tokenizer, render, meter, start, end, stop):
    """Charge the entire possible runtime. Token counters only sum returned usage."""
    ready = read(folder / (STOP + ".preflight.json"))
    check_render(ready, request, False)
    if (entry["label"] != STOP or entry["position"] != POSITION or entry["kind"] != "primary"
            or set(meter["artifacts"]) != {".preflight.json", ".input.json", ".request-wire.json"}
            or read(folder / (STOP + ".input.json")) != {"model": model, "request": request}
            or (folder / (STOP + ".request-wire.json")).read_bytes() != canonical(request)
            or {**offline_render(tokenizer, request), "request_sha256": digest(request)} != render
            or digest(ready["token_ids"]) != render["token_ids_sha256"] or ready["rendered_tokens"] != 8094
            or meter["status"] != "interrupted" or meter["execution_verified"] or not meter["attempted_generation"]
            or any(meter[k] is not None for k in ("started", "ended", "wall_seconds", "prompt_tokens",
                                                  "generated_tokens", "reasoning_tokens", "final_sha256"))
            or not start < stop < end):
        raise ValueError("uncertain interruption or changed request")
    audit = {"execution": False, "status": "interrupted", "contract": None, "raw_id": None,
             "verification_sha256": None, "response_sha256": None, "final_sha256": None, "reasoning_sha256": None,
             "request_sha256": digest(request), "model_sha256": digest(model), "rendered_sha256": ready["rendered_sha256"],
             "token_ids_sha256": digest(ready["token_ids"]), "upstream_ids_sha256": render["token_ids_sha256"]}
    gpu, host = samples(folder)
    observed = memory(interval(gpu, start, end), interval(host, start, end))
    if not observed["gpu_samples"] or not observed["host_samples"] or observed["peak_process_swap_gib"] <= 1:
        raise ValueError("terminal resource samples missing")
    detail = {"reason": "excess swap", "task": 117414, "last_logged_prompt_progress": 3994,
              "submitted_tokens": render["tokens"], "returned_usage": None, "raw_worker_sha256": RAW,
              "earliest_start": start, "stop_observed": stop, "confirmed_absent_by": end,
              "release_sha256": RELEASE, "memory_within_bound": observed}
    return {"attempt": entry, "audit": audit, "files": meter["artifacts"], "interruption": detail,
            "wall_seconds": end - start, "prompt_tokens": 0, "generated_tokens": 0, "reasoning_tokens": 0,
            "api_usd": 0}


def ingest_interruption(block, proof):
    state = block.campaign
    folder = state.archive / ORIGINAL / "panel" / BLOCK
    model, mapping = state.check(folder, BLOCK)
    logs = base.measure(folder)
    session = base.bounds(folder, logs)
    session.update(worker_end=session["end"], end=proof["check_ended"], interrupted=True, release_sha256=RELEASE)
    base.fresh(state.sessions, state.ids, session, [])
    watch = folder.parent / "historical.safety.jsonl"
    rows = [json.loads(line) for line in watch.read_text().splitlines()]
    verify_stop(rows, session["pid"])
    logs["safety"] = {"sha256": sha(watch), "samples": len(rows), "hazard": rows[-1]["hazard"],
                      "max_temperature_c": max(r["temperature_c"] for r in rows),
                      "min_free_bytes": min(r["free_bytes"] for r in rows),
                      "peak_vram_mib": max(r["used_mib"] for r in rows),
                      "min_available_gib": min(r["MemAvailable"] for r in rows) / 2**20,
                      "peak_rss_gib": max(r.get("VmRSS", 0) for r in rows) / 2**20,
                      "peak_process_swap_gib": max(r.get("VmSwap", 0) for r in rows) / 2**20}
    labels = block.inventory["order"][:POSITION]
    if (labels[-1] != STOP or block.calls or logs["api_usd"] or not logs["load_seconds"]
            or set(labels) != logs["requests"].keys() or len(list(folder.glob("*.attempt.json"))) != POSITION
            or len(list(folder.glob("*.receipt.json"))) != POSITION - 1):
        raise ValueError("unexpected historical prefix")
    start = logs["requests"][labels[-2]]["ended"]
    logs["server_tasks"] = slot_evidence(folder, logs, start)
    for i, label in enumerate(labels):
        request = read(folder / (label + ".request-wire.json"))
        base.check_active_request(request["messages"])
        kind, render = base.authorize(block.inventory, i, label, request, state.tokenizer)
        entry = base.attempt(state.budget, folder, i, label, kind, request)
        if read(folder / f"{i+1:03}.attempt.json") != entry:
            raise ValueError("changed reservation or budget")
        meter = logs["requests"][label]
        if label == STOP:
            event = failed_charge(folder, entry, request, model, state.tokenizer, render, meter,
                                  start, session["end"], rows[-1]["epoch"])
        else:
            event = base.settlement(folder, entry, request, model, state.tokenizer, render, state.ids)
            if (read(folder / f"{i+1:03}.receipt.json") != event
                    or not session["start"] <= meter["started"] <= meter["ended"] <= start
                    or any(meter["memory"][k] is None for k in
                           ("peak_rss_gib", "peak_vram_mib", "peak_process_swap_gib", "peak_host_swap_gib"))):
                raise ValueError("unverified completed attempt")
            state.ids.add(event["audit"]["raw_id"])
        state.budget.settle(event)
        block.calls[label], block.sources[label], block.costs[label] = event["audit"], folder, meter
    base.check_sequence(logs, block.calls)
    state.sessions.append(session)
    state.budget.close(session)
    block.segments.append({"run": ORIGINAL, "session": session, "mapping": mapping, "order": labels,
                           "measurements": logs, "recovered": [], "failed_attempt": event,
                           "budget_after": asdict(state.budget)})


class FirstAttempts(base.DiagnosticTransactions):
    def invoke(self, label, messages, schema=None, *, extraction=False):
        if label != STOP:
            return super().invoke(label, messages, schema, extraction=extraction)
        i = len(self.calls)
        audit = self.block.calls[label]
        if (extraction or label in self.calls or i != POSITION - 1 or self.order[i] != label
                or audit["execution"] or audit["status"] != "interrupted" or audit["response_sha256"] is not None
                or audit["request_sha256"] != digest(body(messages, schema=schema, seed=self.seed))):
            raise ValueError("cannot redispatch or substitute the canceled request")
        self.calls[label] = audit
        return {"status": audit["status"], "scorable": False}, ""


class Historical(base.Block):
    def replay(self, live=None):
        tx = FirstAttempts(self, live)
        results = base.workflow(*self.batch, tx, originals=self.campaign.archive.parent if live else None)
        if list(tx.calls)[:len(self.calls)] != list(self.calls):
            raise ValueError("journal differs from the frozen workflow")
        return results, tx


def restore(archive, tokenizer, manifest, batches):
    proof = incident(archive)
    studies = base.run(archive, [ORIGINAL], tokenizer, manifest, batches, through="premises-1437")
    state = base.Campaign(archive, manifest, tokenizer)
    for study in studies.values():
        state.sessions.extend(segment["session"] for segment in study["segments"])
        state.ids.update(call["raw_id"] for record in study["records"].values() for call in record["calls"].values())
    state.budget = base.Budget(**studies["premises-1437"]["segments"][-1]["budget_after"])
    block = Historical(state, BLOCK, batches[BLOCK])
    ingest_interruption(block, proof)
    try:
        block.replay()
    except base.Pending as pending:
        if pending.args != (NEXT,):
            raise ValueError("unexpected next historical request") from pending
    else:
        raise ValueError("no pending historical work")
    print("Verified first attempts through cancellation:", state.budget, "next:", NEXT, flush=True)
    return studies, block


def check_worker(archive, live):
    root = archive / RESUME
    old = read(archive / ORIGINAL / "launch.json")
    launch, started = (read(root / f"{k}.json") for k in ("launch", "started"))
    station = Path(old["cmd"][6])
    cmd = [old["cmd"][0], "-B", "-u", "-m", MODULE, "--root", str(station), "--out",
           str(station / "reviewer-v8" / RESUME / "panel"), "--pin", PIN, "--previous", ORIGINAL]
    source = root / "analysis/diagnostic_continuation.py"
    if (launch["revision"] != REVISION or launch["cmd"] != cmd or started["cmd"] != cmd
            or launch["prior"] != "-" or started["prior"] != "-" or launch["supervisor"] != old["supervisor"]
            or launch["pid"] != int((root / "worker.pid").read_text()) or sha(source) != sha(Path(__file__))
            or started["epoch"] <= incident(archive)["check_ended"]):
        raise ValueError("unrecognized recovery worker or implementation")
    info = {"run": RESUME, "revision": REVISION, "pin": PIN, "earlier": [ORIGINAL], "protocol": base.PROTOCOL,
            "qualification_credit": 0, "launch_sha256": sha(root / "launch.json"),
            "started_sha256": sha(root / "started.json"), "continuation_sha256": sha(source),
            "interrupted_worker_sha256": RAW, "release_sha256": RELEASE}
    panel = root / "panel"
    if live:
        if (archive.parent != station or os.getppid() != launch["pid"] or process_identity(launch["pid"]) != launch["identity"]
                or Path(__file__).resolve() != source.resolve() or (root / "exit-code").exists()
                or {p.name for p in archive.glob(base.PREFIX + "*")} != {ORIGINAL, RESUME}):
            raise ValueError("live recovery requires a new dedicated supervisor and all predecessor evidence")
        panel.mkdir()
        base.first_write(panel / "campaign.json", info)
    elif (read(panel / "campaign.json") != info or int((root / "exit-code").read_text()) != 0
          or read(root / "ended.json")["code"] != 0 or {p.name for p in panel.iterdir() if p.is_dir()} != {BLOCK}):
        raise ValueError("changed or incomplete continuation")
    return panel


def ready(archive):
    owner = archive.parent / "runtime/tandem/gpu-runtime-owner.json"
    proof = incident(archive)
    if (any(process_identity(pid) is not None for pid in proof["absent"])
            or owner.exists() and read(owner) != proof["owner"]):
        raise ValueError("prior runtime still present or another owner")
    sample = resources(archive.parent, owner)
    if (hazard(sample, sample) or sample["oom_kill"] != proof["oom_kill"] or sample["MemAvailable"] < 58 * 2**20
            or sample["used_mib"] > 128 or sample["temperature_c"] >= 70):
        raise ValueError("workstation has not recovered")
    return sample


def finish(studies, block, panel, live):
    state = block.campaign
    if live:
        base.first_write(panel / "before-start.json", ready(state.archive))
        base.execute_segment(block, panel)
    block.ingest(panel / BLOCK)
    study = studies[BLOCK] = block.study()
    before = read(panel / "before-start.json")
    if (state.budget.primary != base.LIMITS["primary"] or state.budget.remaining() < 0
            or hazard(before, before) or not study["segments"][0]["session"]["end"] < before["epoch"]
            <= study["segments"][-1]["session"]["start"]
            or study["segments"][-1]["order"][0] != NEXT
            or study["records"]["brief-13"]["result"]["disposition"] != "incomplete"):
        raise ValueError("incomplete inventory or incorrect treatment of interrupted attempt")
    marker = {"block": BLOCK, "pin": PIN, "budget": asdict(state.budget), "study_sha256": digest(study)}
    end = {"studies": {k: digest(v) for k, v in studies.items()}, "budget": asdict(state.budget),
           "pin": PIN, "protocol": base.PROTOCOL, "qualification_credit": 0, "workers": [ORIGINAL, RESUME],
           "continuation": {"worker": digest(read(panel / "campaign.json")), "before_start": digest(before)}}
    for path, result in ((panel.parent / "historical.complete.json", marker), (panel / "complete.json", end)):
        if live:
            base.first_write(path, result)
        elif read(path) != result:
            raise ValueError("changed completion marker")
    if not live:
        for name, data in studies.items():
            path = state.archive / "reports-1214" / base.REPORT / name / "study.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                if canonical(read(path)) != canonical(data):
                    raise ValueError("changed published study")
            else:
                base.first_write(path, data)
    print("Replayed", study["measurements"]["summary"], end, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--root", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--audit", nargs="+")
    mode.add_argument("--out", type=Path)
    parser.add_argument("--tokenizer", type=Path)
    parser.add_argument("--previous", nargs="+", default=[])
    parser.add_argument("--pin", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    archive = args.archive or args.root / "reviewer-v8"
    if (args.pin != PIN or bool(args.archive) != bool(args.tokenizer)
            or args.audit and args.audit != [ORIGINAL, RESUME]
            or args.previous != ([ORIGINAL] if args.out else [])
            or args.out and (not args.root or args.out != archive / RESUME / "panel" or args.out.exists())
            or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=base.REPO, text=True).strip() != REVISION
            or subprocess.check_output(["git", "status", "--porcelain"], cwd=base.REPO)):
        parser.error("use the original inventory, pinned code and exact continuation chain")
    tokenizer = base.upstream(args.tokenizer) if args.tokenizer else base.station_tokenizer(archive)
    manifest, batches = base.verify(archive, tokenizer, PIN, originals=args.root)
    studies, block = restore(archive, tokenizer, manifest, batches)
    if args.check:
        if args.root:
            print("Current workstation", ready(archive))
    elif args.out:
        with (archive / "diagnostic-v3.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finish(studies, block, check_worker(archive, True), True)
    else:
        finish(studies, block, check_worker(archive, False), False)


if __name__ == "__main__":
    main()
