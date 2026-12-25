"""Reconstruct both documented cancellations and serve only unattempted historical requests.

Use the clean 220b44f checkout and the original, byte-identical incident reader.
Each new worker owns a fresh server. Checkpoints occur before a new reservation,
after the previous response, measurements, verification and settlement are durable.
"""
import argparse
from dataclasses import asdict
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess

from analysis import diagnostic_continuation as first
from briefgen.contracts import canonical, digest, read
from briefgen.runtime import process_identity, sha
from scripts import research_q8_diagnostic_baseline as base
from scripts.research_q8_capture import body, check_render
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import hazard, resources
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_metrics import interval, memory, samples


PIN, REVISION, BLOCK = first.PIN, first.REVISION, first.BLOCK
PREFIX = [first.ORIGINAL, first.RESUME]
MODULE = "analysis.diagnostic_tail"
SOURCE = "5b5ca0d118086a83290d568e952825413a2399f1e278a9c1e83173780abee154"
RAW = "61a0d9a01eabc2721001ccd518c6c64e6ff0bb6dca0e5b42e5042ddade6a9eec"
RELEASE = "ad1fd3b595907aeb57b2d5f12c58b94ef457f1f46b211211696242f344b1b667"
PROOF = "interruption-073-release.json"
STOP, NEXT = "brief-23.explanations", "brief-23.bindings"
POSITION = 73
ISSUE = "task 100462: missing timing or release"
CHECKPOINT = {"settled_calls": 18, "settled_seconds": 4 * 3600}


def incident(archive):
    root = archive / first.RESUME
    path = archive / "reports-1214" / base.REPORT / BLOCK / PROOF
    if (digest(index_files(root)) != RAW or sha(path) != RELEASE or sha(Path(first.__file__)) != SOURCE
            or sha(root / "analysis/diagnostic_continuation.py") != SOURCE):
        raise ValueError("missing or changed second incident archive")
    proof, launch = read(path), read(root / "launch.json")
    finish, ended = read(root / "panel/historical/finished.json"), read(root / "ended.json")
    marker = read(root / "panel/campaign.json")
    if (proof["run"] != first.RESUME or proof["revision"] != REVISION or proof["raw"] != RAW
            or proof["finished"] != finish or proof["files"] != 296 or finish["completed"]
            or proof["boot"] != launch["identity"][0] or proof["boot"] != finish["process"][0]
            or proof["absent"] != [launch["pid"], finish["pid"]] or proof["owner"] is not None
            or proof["active"] or proof["compute_processes"] or proof["sample"]["oom_kill"]
            or proof["locks_free"] != ["diagnostic-v3.lock", "qualification-worker.lock", "gpu.lock"]
            or not finish["end_epoch"] <= ended["epoch"] <= proof["check_started"]
            <= proof["sample"]["epoch"] <= proof["check_ended"] or ended["code"] != 1
            or (root / "exit-code").read_text().strip() != "1" or launch["revision"] != REVISION
            or marker["pin"] != PIN or marker["earlier"] != [first.ORIGINAL]
            or marker["launch_sha256"] != sha(root / "launch.json") or marker["continuation_sha256"] != SOURCE
            or marker["started_sha256"] != sha(root / "started.json") or marker["release_sha256"] != first.RELEASE
            or marker["interrupted_worker_sha256"] != first.RAW or marker["qualification_credit"]
            or "StopCampaign: excess swap" not in (root / "run.log").read_text()):
        raise ValueError("second shutdown was not confirmed")
    healthy(proof["sample"])
    return proof


def healthy(sample):
    if (hazard(sample, sample) or sample["oom_kill"] or sample["MemAvailable"] < 58 * 2**20
            or sample["used_mib"] > 128 or sample["temperature_c"] >= 70 or "pid" in sample):
        raise ValueError("workstation has not recovered")


def slot_evidence(folder, logs, start):
    requests = logs["requests"]
    ordered = {**requests, STOP: {**requests[STOP], "started": start}}
    path = folder / "model.log"
    tasks = base.server_tasks(path, ordered, logs["session_sha256"]["model.log"])
    parts = path.read_text().split("task 100462 | processing task, is_child = 0")
    counts = [int(v) for v in re.findall(r"task 100462 \| n_gen =\s*(\d+)", parts[-1])]
    if (tasks["issues"] != [ISSUE] or tasks["launches"] != 35 or tasks["truncated"]
            or tasks["timed"] != 34 or tasks["released"] != 34 or len(parts) != 2
            or "task 100462 | prompt processing, n_tokens =   8116, progress = 1.00" not in parts[1]
            or not counts or counts[-1] != 4863 or sorted(set(counts)) != counts
            or parts[1].count("cancel task, id_task = 100462") != 1
            or "n_gen =" in parts[1].split("cancel task, id_task = 100462")[-1]
            or "survived SIGKILL" in parts[1]):
        raise ValueError("uncertain second cancellation or server sequence")
    return tasks


def failed_charge(folder, entry, request, model, tokenizer, render, meter, start, end, stop):
    ready = read(folder / (STOP + ".preflight.json"))
    check_render(ready, request, False)
    if (entry["label"] != STOP or entry["position"] != POSITION or entry["kind"] != "primary"
            or entry["run"] != first.RESUME or entry["request_sha256"] != digest(request)
            or (folder / "073.receipt.json").exists()
            or set(meter["artifacts"]) != {".preflight.json", ".input.json", ".request-wire.json"}
            or read(folder / (STOP + ".input.json")) != {"model": model, "request": request}
            or (folder / (STOP + ".request-wire.json")).read_bytes() != canonical(request)
            or {**offline_render(tokenizer, request), "request_sha256": digest(request)} != render
            or digest(ready["token_ids"]) != render["token_ids_sha256"] or ready["rendered_tokens"] != 8120
            or meter["status"] != "interrupted" or meter["execution_verified"] or not meter["attempted_generation"]
            or any(meter[k] is not None for k in ("started", "ended", "wall_seconds", "prompt_tokens",
                                                  "generated_tokens", "reasoning_tokens", "final_sha256"))
            or not start < stop < end):
        raise ValueError("uncertain second interruption or changed request")
    audit = {"execution": False, "status": "interrupted", "contract": None, "raw_id": None,
             "verification_sha256": None, "response_sha256": None, "final_sha256": None, "reasoning_sha256": None,
             "request_sha256": digest(request), "model_sha256": digest(model), "rendered_sha256": ready["rendered_sha256"],
             "token_ids_sha256": digest(ready["token_ids"]), "upstream_ids_sha256": render["token_ids_sha256"]}
    gpu, host = samples(folder)
    observed = memory(interval(gpu, start, end), interval(host, start, end))
    if not observed["gpu_samples"] or not observed["host_samples"] or observed["peak_process_swap_gib"] <= 1:
        raise ValueError("terminal resource samples missing")
    detail = {"reason": "excess swap", "task": 100462, "last_logged_prompt_progress": 8116,
              "last_logged_generation_progress": 4863, "submitted_tokens": render["tokens"],
              "returned_usage": None, "raw_worker_sha256": RAW, "earliest_start": start,
              "stop_observed": stop, "confirmed_absent_by": end, "release_sha256": RELEASE,
              "memory_within_bound": observed}
    return {"attempt": entry, "audit": audit, "files": meter["artifacts"], "interruption": detail,
            "wall_seconds": end - start, "prompt_tokens": 0, "generated_tokens": 0, "reasoning_tokens": 0,
            "api_usd": 0}


def ingest_second(block, proof):
    state = block.campaign
    folder = state.archive / first.RESUME / "panel" / BLOCK
    model, mapping = state.check(folder, BLOCK)
    logs = base.measure(folder)
    session = base.bounds(folder, logs)
    session.update(worker_end=session["end"], end=proof["check_ended"], interrupted=True, release_sha256=RELEASE)
    base.fresh(state.sessions, state.ids, session, [])
    before = read(folder.parent / "before-start.json")
    healthy(before)
    watch = folder.parent / "historical.safety.jsonl"
    rows = [json.loads(line) for line in watch.read_text().splitlines()]
    first.verify_stop(rows, session["pid"])
    logs["safety"] = {"sha256": sha(watch), "samples": len(rows), "hazard": rows[-1]["hazard"],
                      "max_temperature_c": max(r["temperature_c"] for r in rows),
                      "min_free_bytes": min(r["free_bytes"] for r in rows),
                      "peak_vram_mib": max(r["used_mib"] for r in rows),
                      "min_available_gib": min(r["MemAvailable"] for r in rows) / 2**20,
                      "peak_rss_gib": max(r.get("VmRSS", 0) for r in rows) / 2**20,
                      "peak_process_swap_gib": max(r.get("VmSwap", 0) for r in rows) / 2**20}
    order = block.inventory["order"]
    labels = order[first.POSITION:POSITION]
    if (list(block.calls) != order[:first.POSITION] or labels[0] != first.NEXT or labels[-1] != STOP
            or not state.sessions[-1]["end"] < before["epoch"] <= session["start"]
            or logs["api_usd"] or not logs["load_seconds"] or set(labels) != logs["requests"].keys()
            or len(list(folder.glob("*.attempt.json"))) != 35 or len(list(folder.glob("*.receipt.json"))) != 34):
        raise ValueError("unexpected second historical segment")
    start = logs["requests"][labels[-2]]["ended"]
    logs["server_tasks"] = slot_evidence(folder, logs, start)
    calls = {}
    for i, label in enumerate(labels, first.POSITION):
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
        calls[label] = block.calls[label] = event["audit"]
        block.sources[label], block.costs[label] = folder, meter
    base.check_sequence(logs, calls)
    state.sessions.append(session)
    state.budget.close(session)
    block.segments.append({"run": first.RESUME, "session": session, "mapping": mapping, "order": labels,
                           "measurements": logs, "recovered": [], "failed_attempt": event,
                           "budget_after": asdict(state.budget)})


class Checkpoint(Exception):
    """No reservation or dispatch has been made for the named request."""


def due(count, seconds):
    return count >= CHECKPOINT["settled_calls"] or seconds >= CHECKPOINT["settled_seconds"]


def verify_safety(path, pid):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if (not rows or not any(r.get("pid") == pid for r in rows)
            or any(r.get("pid", pid) != pid or r["hazard"] or hazard(r, rows[0]) for r in rows)
            or any(b["epoch"] <= a["epoch"] for a, b in zip(rows, rows[1:]))):
        raise ValueError("unexpected checkpoint safety log")


class Transactions(first.FirstAttempts):
    def invoke(self, label, messages, schema=None, *, extraction=False):
        i = len(self.calls)
        if label == STOP:
            audit = self.block.calls[label]
            if (extraction or label in self.calls or i != POSITION - 1 or self.order[i] != label
                    or audit["execution"] or audit["status"] != "interrupted" or audit["response_sha256"] is not None
                    or audit["request_sha256"] != digest(body(messages, schema=schema, seed=self.seed))):
                raise ValueError("cannot redispatch or substitute the second cancellation")
            self.calls[label] = audit
            return {"status": audit["status"], "scorable": False}, ""
        if self.live and i >= len(self.order) and due(
                i - len(self.order), self.budget.model_seconds - self.block.campaign.budget.model_seconds):
            if extraction or label in self.calls:
                raise ValueError("unexpected retry at checkpoint")
            raise Checkpoint(label)
        return super().invoke(label, messages, schema, extraction=extraction)


class Historical(base.Block):
    def replay(self, live=None):
        tx = Transactions(self, live)
        results = base.workflow(*self.batch, tx, originals=self.campaign.archive.parent if live else None)
        if list(tx.calls)[:len(self.calls)] != list(self.calls):
            raise ValueError("journal differs from the frozen workflow")
        return results, tx

    def pending(self):
        try:
            self.replay()
        except base.Pending as pending:
            return pending.args[0]
        return None


def restore(archive, tokenizer, manifest, batches):
    proof = incident(archive)
    studies, original = first.restore(archive, tokenizer, manifest, batches)
    block = Historical(original.campaign, BLOCK, batches[BLOCK])
    block.calls, block.sources, block.costs = original.calls, original.sources, original.costs
    block.segments = original.segments
    ingest_second(block, proof)
    if block.pending() != NEXT:
        raise ValueError("expected only the unattempted binding request next")
    print("Verified through both cancellations:", block.campaign.budget, "next:", NEXT, flush=True)
    return studies, block


def name_for(index):
    if index < len(PREFIX):
        raise ValueError("both incident workers must be present")
    return base.PREFIX + f"resume-{index}-" + REVISION[:7]


def worker(block, earlier, live):
    archive = block.campaign.archive
    name = name_for(len(earlier))
    root = archive / name
    panel = root / "panel"
    old = read(archive / first.ORIGINAL / "launch.json")
    launch, started = (read(root / f"{k}.json") for k in ("launch", "started"))
    station = Path(old["cmd"][6])
    cmd = [old["cmd"][0], "-B", "-u", "-m", MODULE, "--root", str(station), "--out",
           str(station / "reviewer-v8" / name / "panel"), "--pin", PIN, "--previous", *earlier]
    source = root / "analysis/diagnostic_tail.py"
    if (launch["revision"] != REVISION or launch["cmd"] != cmd or started["cmd"] != cmd
            or launch["prior"] != "-" or started["prior"] != "-" or launch["supervisor"] != old["supervisor"]
            or launch["pid"] != int((root / "worker.pid").read_text()) or sha(source) != sha(Path(__file__))
            or sha(root / "analysis/diagnostic_continuation.py") != SOURCE
            or not block.campaign.sessions[-1]["end"] < launch["epoch"] <= started["epoch"]):
        raise ValueError("unrecognized historical checkpoint worker")
    info = {"run": name, "revision": REVISION, "pin": PIN, "earlier": earlier, "protocol": base.PROTOCOL,
            "qualification_credit": 0, "launch_sha256": sha(root / "launch.json"),
            "started_sha256": sha(root / "started.json"), "tail_sha256": sha(source),
            "continuation_sha256": SOURCE, "interrupted_workers": [first.RAW, RAW],
            "release_proofs": [first.RELEASE, RELEASE], "checkpoint": CHECKPOINT,
            "budget_before": asdict(block.campaign.budget), "next": block.pending()}
    if live:
        if (archive.parent != station or os.getppid() != launch["pid"] or process_identity(launch["pid"]) != launch["identity"]
                or Path(__file__).resolve() != source.resolve() or (root / "exit-code").exists()
                or {p.name for p in archive.glob(base.PREFIX + "*")} != {*earlier, name}):
            raise ValueError("live recovery requires a fresh supervisor and the exact predecessor chain")
        panel.mkdir()
        base.first_write(panel / "campaign.json", info)
    elif (read(panel / "campaign.json") != info or int((root / "exit-code").read_text()) != 0
          or read(root / "ended.json")["code"] != 0 or {p.name for p in panel.iterdir() if p.is_dir()} != {BLOCK}):
        raise ValueError("incomplete or changed checkpoint worker")
    return panel


def ready(state):
    owner = state.archive.parent / "runtime/tandem/gpu-runtime-owner.json"
    if owner.exists() or any(process_identity(s["pid"]) for s in state.sessions[-2:]):
        raise ValueError("previous serving process or GPU lease remains")
    sample = resources(state.archive.parent, owner)
    healthy(sample)
    return sample


def seal(path, value, live):
    if live:
        base.first_write(path, value)
    elif read(path) != value:
        raise ValueError(f"changed checkpoint or completion: {path.name}")


def segment(block, earlier, live):
    panel = worker(block, earlier, live)
    state = block.campaign
    folder = panel / BLOCK
    paused = None
    if live:
        base.first_write(panel / "before-start.json", ready(state))
        try:
            base.execute_segment(block, panel)
        except Checkpoint as pending:
            paused = pending.args[0]
    before = read(panel / "before-start.json")
    healthy(before)
    previous = state.sessions[-1]["end"]
    initial = state.budget.model_seconds
    block.ingest(folder)
    data = block.segments[-1]
    finish = read(folder / "finished.json")
    verify_safety(panel / (BLOCK + ".safety.jsonl"), data["session"]["pid"])
    n = len(data["order"])
    last = read(folder / f"{len(block.calls):03}.attempt.json")
    after = asdict(state.budget)
    next_label = block.pending()
    if (not n or data["recovered"] or not previous < before["epoch"] <= data["session"]["start"]
            or due(n - 1, last["before"]["model_seconds"] - initial)
            or finish["completed"] != (next_label is None) or (live and next_label != paused)
            or data["measurements"]["server_tasks"]["released"] != n):
        raise ValueError("unsettled, repeated or unexpected historical checkpoint")
    if next_label is not None:
        if (not due(n, after["model_seconds"] - initial) or (folder / "results.json").exists()
                or (panel / "complete.json").exists() or (panel.parent / "historical.complete.json").exists()):
            raise ValueError("unexpected or premature pause")
        seal(panel / "checkpoint.json", {"next": next_label, "next_position": len(block.calls) + 1,
             "budget": after, "segment_sha256": digest(data), "policy": CHECKPOINT}, live)
        print("Checkpoint after", len(block.calls), "next:", next_label, after, flush=True)
    elif (panel / "checkpoint.json").exists():
        raise ValueError("checkpoint after completion")
    return next_label


def finish(studies, block, names, live):
    state = block.campaign
    panel = state.archive / names[-1] / "panel"
    study = studies[BLOCK] = block.study()
    if (state.budget.primary != base.LIMITS["primary"] or state.budget.remaining() < 0
            or len(study["segments"]) != len(names) or study["segments"][2]["order"][0] != NEXT
            or any(study["records"][k]["result"]["disposition"] != "incomplete" for k in ("brief-13", "brief-23"))):
        raise ValueError("incomplete inventory or incorrect treatment of cancellations")
    seal(panel.parent / "historical.complete.json",
         {"block": BLOCK, "pin": PIN, "budget": asdict(state.budget), "study_sha256": digest(study)}, live)
    end = {"studies": {k: digest(v) for k, v in studies.items()}, "budget": asdict(state.budget),
           "pin": PIN, "protocol": base.PROTOCOL, "qualification_credit": 0, "workers": names,
           "continuation": {w: {k: sha(state.archive / w / "panel" / k)
                            for k in ("campaign.json", "before-start.json", "checkpoint.json")
                            if (state.archive / w / "panel" / k).is_file()} for w in names[1:]}}
    seal(panel / "complete.json", end, live)
    if not live:
        for name, data in studies.items():
            path = state.archive / "reports-1214" / base.REPORT / name / "study.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                if canonical(read(path)) != canonical(data):
                    raise ValueError("changed published study")
            else:
                base.first_write(path, data)
    print("Complete:", study["measurements"]["summary"], end, flush=True)


def run(archive, tokenizer, manifest, batches, names, *, out=None, audit=False, station=False):
    if names != PREFIX + [name_for(i) for i in range(len(PREFIX), len(names))]:
        raise ValueError("require the ordered history of all diagnostic workers")
    studies, block = restore(archive, tokenizer, manifest, batches)
    pending = NEXT
    for i in range(len(PREFIX), len(names)):
        if pending is None:
            raise ValueError("additional worker after completion")
        pending = segment(block, names[:i], False)
    if audit:
        if pending is not None:
            raise ValueError("cannot publish an incomplete campaign")
        finish(studies, block, names, False)
    elif pending is None:
        raise ValueError("campaign already completed")
    elif out:
        if out != archive / name_for(len(names)) / "panel" or out.exists():
            raise ValueError("only a new ordered worker can continue")
        with (archive / "diagnostic-v3.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if segment(block, names, True) is None:
                finish(studies, block, [*names, out.parent.name], True)
    elif station:
        print("Current workstation", ready(block.campaign), flush=True)
    return block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--root", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", nargs="+")
    mode.add_argument("--audit", nargs="+")
    mode.add_argument("--out", type=Path)
    parser.add_argument("--tokenizer", type=Path)
    parser.add_argument("--previous", nargs="+")
    parser.add_argument("--pin", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    archive = args.archive or args.root / "reviewer-v8"
    if (args.pin != PIN or bool(args.archive) != bool(args.tokenizer) or bool(args.out) != bool(args.previous)
            or args.out and not args.root
            or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=base.REPO, text=True).strip() != REVISION
            or subprocess.check_output(["git", "status", "--porcelain"], cwd=base.REPO)):
        parser.error("require the exact frozen diagnostic and predecessor chain")
    tokenizer = base.upstream(args.tokenizer) if args.tokenizer else base.station_tokenizer(archive)
    manifest, batches = base.verify(archive, tokenizer, PIN, originals=args.root)
    run(archive, tokenizer, manifest, batches, args.check or args.audit or args.previous,
        out=args.out, audit=bool(args.audit), station=bool(args.root))


if __name__ == "__main__":
    main()
