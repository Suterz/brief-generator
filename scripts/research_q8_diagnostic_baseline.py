"""Local B-direct/1 diagnostic only. Reconstruct every decision from authenticated first attempts."""
import argparse
from dataclasses import asdict, replace
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import time

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import process_identity, sha
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_benchmark_scope import check_active_request
from scripts.research_q8_audit import check_sequence, read_session, upstream
from scripts.research_q8_capture import body, capture
from scripts.research_q8_crossover import REPO, session
from scripts.research_q8_diagnostic_inventory import (
    BLOCKS, INVENTORY, LIMITS, PROTOCOL, SHARDS, construct, verify,
)
from scripts.research_q8_diagnostic_ledger import (
    Budget, attempt, authorize, ensure_server, first_write, safety, settlement,
)
from scripts.research_q8_installation import check_mapping
from scripts.research_q8_metrics import measure, optional, summarize
from scripts.research_q8_protocol import Transactions, implementation, workflow
from scripts.research_q8_qualification import records, reference
from scripts.research_q8_selection import fresh, metadata, session_identity, station_tokenizer
from scripts.research_q8_telemetry import server_tasks


PREFIX = "q8-1214-diagnostic-"
MODULE = "scripts.research_q8_diagnostic_baseline"
REPORT = "diagnostic-v3"


class Pending(Exception):
    """The journal ends at a clean boundary before the next request."""


def worker(archive, name, earlier, pin, *, live=False):
    """Require a dedicated detached worker. Its identity cannot be used as a qualification run."""
    if not re.fullmatch(PREFIX + r"(?:resume-\d+-)?[0-9a-f]{7}", name):
        raise ValueError("unexpected diagnostic worker name")
    folder = archive / name
    launch, start = (read(folder / f"{k}.json") for k in ("launch", "started"))
    revision, cmd = launch["revision"], launch["cmd"]
    base = Path(cmd[6])
    suffix = ["--previous", *earlier] if earlier else []
    if (not re.fullmatch("[a-f0-9]{40}", revision) or not name.endswith("-" + revision[:7])
            or bool(earlier) != name.startswith(PREFIX + "resume-")
            or launch["pid"] != int((folder / "worker.pid").read_text())
            or start["cmd"] != cmd or start["prior"] != "-" or launch["prior"] != "-"
            or cmd[1:] != ["-B", "-u", "-m", MODULE, "--root", str(base), "--out",
                           str(base / "reviewer-v8" / name / "panel"), "--pin", pin, *suffix]):
        raise ValueError("different launch, inventory or predecessor chain")
    if live and (archive.parent.resolve() != base.resolve()
                 or process_identity(launch["pid"]) != launch["identity"] or os.getppid() != launch["pid"]
                 or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip() != revision):
        raise ValueError("execution requires the pinned live supervisor and clean checkout")
    return {"run": name, "revision": revision, "pin": pin, "earlier": earlier, "protocol": PROTOCOL,
            "qualification_credit": 0, "launch_sha256": sha(folder / "launch.json"),
            "started_sha256": sha(folder / "started.json")}


def validate_workers(archive, names, pin, *, live=False, partial=False):
    if (not names or len(set(names)) != len(names)
            or (live and {p.name for p in archive.glob(PREFIX + "*")} != set(names))):
        raise ValueError("retain every diagnostic worker exactly once")
    revision = None
    for i, name in enumerate(names):
        last = i == len(names) - 1
        current = live and last
        info = worker(archive, name, names[:i], pin, live=current)
        folder = archive / name
        if revision and revision != info["revision"]:
            raise ValueError("diagnostic revision changed")
        revision = info["revision"]
        if current:
            (folder / "panel").mkdir()
            first_write(folder / "panel/campaign.json", info)
        elif read(folder / "panel/campaign.json") != info:
            raise ValueError("changed campaign launch")
        if not current and not (last and partial):
            if (folder / "exit-code").exists():
                code = int((folder / "exit-code").read_text())
                if last != (code == 0) or optional(folder / "ended.json").get("code", code) != code:
                    raise ValueError("unexpected worker termination or retry after completion")
            elif last or (live and process_identity(int((folder / "worker.pid").read_text())) ==
                          read(folder / "launch.json")["identity"]):
                raise ValueError("cannot continue an active worker or declare missing receipts complete")
        if any(p.name not in BLOCKS for p in (folder / "panel").iterdir() if p.is_dir()):
            raise ValueError("unexpected diagnostic block")


def bounds(folder, metrics):
    """Recover only a fully attested prefix after an unclean shutdown. Never simulate a model answer."""
    if (folder / "finished.json").exists():
        return session_identity(folder)
    env, live = read(folder / "environment.json"), read(folder / "runtime.json")
    last = max(row["ended"] for row in metrics["requests"].values())
    # Charge an additional 30 seconds for the missing shutdown receipt in an interrupted session.
    return {"boot": env["boot"], "pid": live["pid"], "model_sha256": digest(live["model"]),
            "start": env["started_epoch"], "end": last + 30, "runtime_sha256": sha(folder / "runtime.json"),
            "finished_sha256": None, "interrupted": True}


class Campaign:
    def __init__(self, archive, manifest, tokenizer):
        self.archive, self.manifest, self.tokenizer = archive, manifest, tokenizer
        self.pin = digest(manifest)
        self.budget = Budget(self.pin)
        baseline = reference(archive)
        self.ids, self.sessions = set(baseline["raw_ids"]), list(baseline["sessions"])
        self.directory = metadata(archive, baseline["runs"]["install"])

    def check(self, folder, block):
        model = read_session(folder, MODEL)
        mapping = check_mapping(folder, self.directory)
        run = folder.parent.parent
        launch = read(run / "launch.json")
        env = read(folder / "environment.json")
        if (mapping["snapshots_sha256"] != SHARDS or digest(model) != self.sessions[-1]["model_sha256"]
                or env["revision"] != launch["revision"] or env["boot"] != launch["identity"][0]
                or env["started_epoch"] < read(run / "started.json")["epoch"]
                or read(folder / "study.json") != self.manifest["blocks"][block]["config"]):
            raise ValueError("execution differs from the pinned weights, worker or diagnostic config")
        return model, mapping


class Block:
    """One logical block can span several fresh servers only after an interruption."""
    def __init__(self, campaign, name, batch):
        self.campaign, self.name, self.batch = campaign, name, batch
        self.inventory = campaign.manifest["blocks"][name]
        self.config = self.inventory["config"]
        self.segments, self.calls, self.sources, self.costs = [], {}, {}, {}
        if batch[0] != self.config or self.config["implementation"] != implementation():
            raise ValueError("changed diagnostic workload")

    def ingest(self, folder):
        """Recompute the budget, prompt, raw answer, telemetry and journal for each completed attempt."""
        state = self.campaign
        model, mapping = state.check(folder, self.name)
        run = folder.parent.parent
        metrics = measure(folder)
        identity = bounds(folder, metrics)
        fresh(state.sessions, state.ids, identity, [])
        finish = optional(folder / "finished.json")
        env_end = optional(run / "ended.json")
        if (finish and (finish["pid"] != identity["pid"] or finish["process"][0] != identity["boot"]
                        or (env_end and identity["end"] > env_end["epoch"]))):
            raise ValueError("unmatched server identity or interval")
        metrics["server_tasks"] = server_tasks(folder / "model.log", metrics["requests"],
                                               metrics["session_sha256"]["model.log"])
        if metrics["server_tasks"]["issues"] or metrics["api_usd"] != 0 or not metrics["load_seconds"]:
            raise ValueError(f"server accounting failure: {metrics['server_tasks']['issues']}")
        watch = folder.parent / (self.name + ".safety.jsonl")
        samples = [json.loads(line) for line in watch.read_text().splitlines()]
        if not samples or any(s["hazard"] for s in samples):
            raise ValueError("missing safety observations or unsafe resources")
        metrics["safety"] = {"sha256": sha(watch), "samples": len(samples),
                             "max_temperature_c": max(s["temperature_c"] for s in samples),
                             "min_free_bytes": min(s["free_bytes"] for s in samples),
                             "peak_vram_mib": max(s["used_mib"] for s in samples),
                             "min_available_gib": min(s["MemAvailable"] for s in samples) / 2**20,
                             "peak_rss_gib": max(s.get("VmRSS", 0) for s in samples) / 2**20,
                             "peak_process_swap_gib": max(s.get("VmSwap", 0) for s in samples) / 2**20}
        calls, recovered = {}, []
        attempts = sorted(folder.glob("*.attempt.json"))
        receipts = set(folder.glob("*.receipt.json"))
        for path in attempts:
            index = len(self.calls)
            entry = read(path)
            label = entry["label"]
            if (path.name != f"{index + 1:03}.attempt.json" or label in self.calls
                    or label not in metrics["requests"] or Path(label).name != label):
                raise ValueError("duplicate, out-of-order or interrupted first attempt; do not retry")
            request = read(folder / f"{label}.request-wire.json")
            check_active_request(request["messages"])
            kind, render = authorize(self.inventory, index, label, request, state.tokenizer)
            if entry != attempt(state.budget, folder, index, label, kind, request):
                raise ValueError("first-attempt journal changed")
            event = settlement(folder, entry, request, model, state.tokenizer, render, state.ids)
            receipt = folder / f"{index + 1:03}.receipt.json"
            if receipt in receipts:
                if read(receipt) != event:
                    raise ValueError("receipt changed after capture")
                receipts.remove(receipt)
            elif finish.get("completed") or path != attempts[-1]:
                raise ValueError("unsealed attempt in completed work")
            else:
                recovered.append(event)
            cost = metrics["requests"][label]
            if (not identity["start"] <= cost["started"] <= cost["ended"] <= identity["end"]
                    or any(cost["memory"][k] is None for k in
                           ("peak_vram_mib", "peak_rss_gib", "peak_host_swap_gib", "peak_process_swap_gib"))):
                raise ValueError("unmatched execution interval or missing memory samples")
            state.budget.settle(event)
            state.ids.add(event["audit"]["raw_id"])
            calls[label] = self.calls[label] = event["audit"]
            self.sources[label], self.costs[label] = folder, cost
        check_sequence(metrics, calls)
        if receipts or (finish.get("completed") and (finish["order"] != list(calls)
                                                    or finish["budget"] != asdict(state.budget)
                                                    or not (folder / "results.json").is_file())):
            raise ValueError("receipt sequence or budget differs from the worker")
        state.sessions.append(identity)
        state.budget.close(identity)
        self.segments.append({"run": run.name, "session": identity, "mapping": mapping, "order": list(calls),
                              "measurements": metrics, "recovered": recovered, "budget_after": asdict(state.budget)})

    def replay(self, live=None):
        tx = DiagnosticTransactions(self, live)
        results = workflow(*self.batch, tx, originals=self.campaign.archive.parent if live else None)
        if list(tx.calls)[:len(self.calls)] != list(self.calls):
            raise ValueError("journal contains calls that were not requested by the workflow")
        return results, tx

    def study(self):
        results, tx = self.replay()
        if list(tx.calls) != list(self.calls) or len(self.calls) < len(self.inventory["order"]):
            raise ValueError("incomplete diagnostic")
        last = next(reversed(self.sources.values()))
        if (last / "results.json").exists() and canonical(results) != canonical(read(last / "results.json")):
            raise ValueError("live and replayed decisions differ")
        costs = {"summary": summarize(list(self.costs.values())), "requests": self.costs, "api_usd": 0}
        rows = records(last, self.batch[1], self.config, results, tx, costs, call_folders=self.sources)
        return {"run": "diagnostic-v3-" + self.name, "protocol": PROTOCOL, "qualification_credit": 0,
                "inventory_sha256": self.campaign.pin, "config": self.config, "records": rows,
                "segments": self.segments, "order": list(self.calls), "measurements": costs}


class DiagnosticTransactions:
    """Replay a verified prefix without sending it to a server. Dispatch only the exact next request."""
    def __init__(self, block, live=None):
        self.block, self.live = block, live
        self.calls, self.seals = {}, {}
        self.order = list(block.calls)
        self.seed = block.config["seed"]
        self.budget = replace(block.campaign.budget)
        self.ids = set(block.campaign.ids)
        self.identity = process_identity(live.runtime_pid) if live else None

    def invoke(self, label, messages, schema=None, *, extraction=False):
        if extraction or label in self.calls:
            raise ValueError("no extraction or retries")
        request = body(messages, schema=schema, seed=self.seed)
        index = len(self.calls)
        if index < len(self.order):
            if self.order[index] != label or self.block.calls[label]["request_sha256"] != digest(request):
                raise ValueError("recorded request differs from the reconstructed workflow")
            folder = self.block.sources[label]
            self.calls[label] = self.block.calls[label]
        elif self.live is None:
            raise Pending(label)
        else:
            state = self.block.campaign
            folder = self.live.out
            kind, render = authorize(self.block.inventory, index, label, request, state.tokenizer)
            entry = attempt(self.budget, folder, index, label, kind, request)
            ensure_server(self.live, self.identity)
            first_write(folder / f"{index + 1:03}.attempt.json", entry)
            capture(self.live, label, messages, schema=schema, seed=self.seed,
                    expected={"rendered_sha256": render["prompt_sha256"], "rendered_tokens": render["tokens"]})
            ensure_server(self.live, self.identity)
            event = settlement(folder, entry, request, self.live.identity, state.tokenizer, render, self.ids)
            self.budget.settle(event)
            self.calls[label] = event["audit"]
            self.ids.add(event["audit"]["raw_id"])
            first_write(folder / f"{index + 1:03}.receipt.json", event)
            print("settled", self.block.name, index + 1, kind, round(self.budget.model_seconds, 3), flush=True)
        status = read(folder / f"{label}.verification.json")
        final = read(folder / f"{label}.response.json")["choices"][0]["message"].get("content")
        return status, final if status["scorable"] else ""

    def bundle(self, root, case, ref, original, amended):
        folders = set(self.block.sources.values())
        if self.live:
            folders.add(self.live.out)
        matches = [p for p in folders if (p / f"{case}.original-bundle.json").exists()]
        if matches:
            folder, = matches
            tx = Transactions(folder, self.seed, model={})
        elif self.live:
            tx = Transactions(self.live.out, self.seed, call=self.live)
        else:
            raise Pending("historical copy " + case)
        return tx.bundle(root, case, ref, original, amended)


def execute_segment(block, out):
    state = block.campaign
    folder = out / block.name
    print("starting", block.name, "remaining model seconds", state.budget.remaining(), flush=True)
    finish = None
    try:
        with safety(state.archive.parent, out / (block.name + ".safety.jsonl"), state.budget.remaining()):
            with session(state.archive.parent, folder, MODEL) as call:
                identity = process_identity(call.runtime_pid)
                ensure_server(call, identity)
                finish = {"pid": call.runtime_pid, "process": identity, "completed": False}
                first_write(folder / "study.json", block.config)
                model, _ = state.check(folder, block.name)
                env = read(folder / "environment.json")
                fresh(state.sessions, state.ids, {"start": env["started_epoch"], "end": time.time(),
                      "boot": env["boot"], "pid": call.runtime_pid, "runtime_sha256": sha(folder / "runtime.json")}, [])
                if model != call.identity:
                    raise ValueError("server and client model mismatch")
                results, tx = block.replay(call)
                ensure_server(call, identity)
                first_write(folder / "results.json", results)
                finish.update(completed=True, order=list(tx.calls)[len(block.calls):], budget=asdict(tx.budget))
    finally:
        if finish is not None:
            first_write(folder / "finished.json", {**finish, "end_epoch": time.time()})


def run(archive, names, tokenizer, manifest, batches, *, out=None, through=None):
    """No grades are read by this driver. Progress depends only on integrity, safety and authorization."""
    state = Campaign(archive, manifest, tokenizer)
    validate_workers(archive, names, state.pin, live=out is not None, partial=through is not None)
    workers = [archive / name for name in names]
    history = [(position, name) for position, w in enumerate(workers) for name in BLOCKS
               if (w / "panel" / name).exists()]
    if [name for _, name in history] != sorted((name for _, name in history), key=list(BLOCKS).index):
        raise ValueError("diagnostic sessions out of order")
    studies = {}
    for name in BLOCKS:
        block = Block(state, name, batches[name])
        for i, past in history:
            if past == name:
                block.ingest(workers[i] / "panel" / name)
        try:
            study = block.study()
        except Pending:
            if (out is None or any(optional(w / "panel" / name / "finished.json").get("completed") for w in workers)
                    or any(list(BLOCKS).index(other) > list(BLOCKS).index(name) for _, other in history)):
                raise ValueError(f"{name}: incomplete predecessor; no retry") from None
            execute_segment(block, out)
            block.ingest(out / name)
            study = block.study()
        studies[name] = study
        marker = {"block": name, "pin": state.pin, "budget": asdict(state.budget), "study_sha256": digest(study)}
        events = [p for w in workers if (p := w / (name + ".complete.json")).exists()]
        if not events and out is not None:
            first_write(out.parent / (name + ".complete.json"), marker)
        elif len(events) != 1 or read(events[0]) != marker:
            raise ValueError("changed block completion marker")
        print("verified", name, study["measurements"]["summary"], flush=True)
        if through == name:
            return studies
    if state.budget.primary != LIMITS["primary"]:
        raise ValueError("incomplete primary inventory")
    end = {"studies": {k: digest(v) for k, v in studies.items()}, "budget": asdict(state.budget),
           "pin": state.pin, "protocol": PROTOCOL, "qualification_credit": 0, "workers": names}
    if out is not None:
        first_write(out / "complete.json", end)
    elif read(workers[-1] / "panel/complete.json") != end:
        raise ValueError("changed campaign ledger")
    return studies


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--root", type=Path)
    source.add_argument("--archive", type=Path)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--pin")
    cli.add_argument("--freeze", action="store_true")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--previous", nargs="+", default=[])
    cli.add_argument("--audit", nargs="+")
    cli.add_argument("--through", choices=BLOCKS)
    args = cli.parse_args()
    os.umask(0o077)
    archive = args.archive or args.root / "reviewer-v8"
    if (args.tokenizer and args.root or args.previous and not args.out or args.through and not args.audit
            or args.out and (not args.root or args.audit or args.out.name != "panel"
                             or args.out.parent.parent != archive or args.out.exists())):
        cli.error("use a new detached diagnostic worker or a separate offline inspection")
    tokenizer = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(archive)
    if args.freeze:
        if args.pin or args.audit or args.out:
            cli.error("freeze the inventory separately before authorizing inference")
        result, _ = construct(archive, archive / "reports-1214" / INVENTORY, tokenizer, originals=args.root)
        print("inventory", digest(result), result["population"])
        return
    manifest, batches = verify(archive, tokenizer, args.pin, originals=args.root)
    print("authenticated", digest(manifest), flush=True)
    if args.out:
        with (archive / "diagnostic-v3.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(archive, [*args.previous, args.out.parent.name], tokenizer, manifest, batches, out=args.out)
    elif args.audit:
        studies = run(archive, args.audit, tokenizer, manifest, batches, through=args.through)
        for block, study in studies.items():
            folder = archive / "reports-1214" / REPORT / block
            folder.mkdir(parents=True, exist_ok=True)
            dest = folder / "study.json"
            if dest.exists():
                if canonical(read(dest)) != canonical(study):
                    raise ValueError("study changed after independent inspection")
            else:
                first_write(dest, study)


if __name__ == "__main__":
    main()
