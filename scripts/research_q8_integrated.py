"""Frozen single-brief experiments on unsealed inputs. No access to a model grading key."""
import argparse
import csv
from dataclasses import asdict, replace
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from briefgen.contracts import digest, read
from briefgen.educational_quality import ACTIVE_SHA, ACTIVE_MANIFEST, check_manifest
from briefgen.review_bundle import bind
from briefgen.review_revision import Revision
from briefgen import reviewer_integrated as reviewer
from briefgen.runtime import process_identity, sha
from scripts import research_integrated_author as author
from scripts import research_q8_objections as objections
from scripts import research_q8_educational as educational
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_benchmark_scope import check_active_request
from scripts.research_q8_audit import check_sequence, read_session, upstream
from scripts.research_q8_capture import body, capture
from scripts.research_q8_crossover import REPO, session
from scripts.research_q8_diagnostic_inventory import INVENTORY, SHARDS
from scripts.research_q8_diagnostic_ledger import (
    Budget, attempt, authorize, ensure_server, first_write, hazard, safety, settlement,
)
from scripts.research_q8_inputs import check_packet, offline_render
from scripts.research_q8_installation import check_mapping
from scripts.research_q8_metrics import measure
from scripts.research_q8_protocol import implementation
from scripts.research_q8_selection import fresh, metadata, session_identity, station_tokenizer
from scripts.research_q8_telemetry import server_tasks


PROTOCOL = "Integrated/1"
BASE = "bbcd90f1736d3b8f0fda911553b3d8d99768c7e18e081a38b06c3132442b468d"
PUBLICATION = "c798e10fb0fd30b12c6b3049ea410e9e2aab3708b2adce7514726655a353069b"
WEIGHTS = "efa1bace068c06824ca5bcf22a328e40bdb4063179c4a82c433fc46f131d965b"
INSTALL = "q8-install-1214-a51f315"
RUBRIC = REPO / "agent-context/integrated-rubric.md"
TRANSFER = "60494715e4674c0f96e1ab84244ea539496e4c54d048c17090f6b8165020a426"
SCOPE_CONTRASTS = "3f7a92b9c873670b04bddd7f2d37f2ffcb0c1ce2e521d66ab08e14e37b1eaac2"
AUTHORED = {"transfer": ("integrated-transfer-v1", TRANSFER, 26),
            "scope-contrasts": ("integrated-scope-contrasts-v1", SCOPE_CONTRASTS, 8)}
INITIAL_REQUESTS = "b9f7f77a866af47e71faaf99e630df36d60037f562120425acf271eef898ee8e"
PACKET_REQUESTS = "ccefc93542d56bc9270c73f793dab683e4424b196faa6105759cc34dec2aeff2"
# Keep dispatched orders with their generating checkout, including older
# experiments that predate the reservation by ordered request digest.
FROZEN_REQUESTS = {
    INITIAL_REQUESTS: "82497d9",
    "792755bf2f1f1c44b0a0be035eba3a231c85237d72924383d0ec7ba8b32b62e9": "d58153a",
    "30ddf4231795cd727a1b7912cf8ddd65cae84224fd8b55737c86837fbaaa53aa": "fccdd9f",
    PACKET_REQUESTS: "648ca58",
}
PANELS = {
    # Seed, serving hours and one-based positions in the published order, never label order.
    "science": (437, 10, [
        ("historical", 10), ("historical", 21), ("development", 19), ("matched", 7),
        ("historical", 16), ("development", 14), ("historical", 2), ("matched", 9),
    ]),
    "citations": (437, 10, [
        ("matched", 1), ("matched", 10), ("development", 20), ("matched", 16),
        ("matched", 2), ("matched", 3), ("development", 3), ("matched", 18),
    ]),
    "scope": (437, 10, [
        ("historical", 8), ("matched", 11), ("development", 13), ("development", 18),
        ("historical", 14), ("matched", 15), ("development", 16), ("development", 5),
    ]),
    "conditions": (437, 6, [
        ("matched", 4), ("development", 40), ("matched", 13),
        ("matched", 5), ("matched", 17), ("development", 17),
    ]),
    "classroom": (437, 12, [("premises-437", i) for i in range(1, 17)]),
    "classroom-repeat": (1437, 12, [("premises-1437", i) for i in range(1, 17)]),
    "transfer": (437, 18, [("transfer", i) for i in range(1, 27)]),
}
PANELS["science-relations"] = PANELS["science"]
PANELS["science-packet"] = PANELS["science"]
PANELS["science-packet-lesson"] = PANELS["science"]
PANELS["science-packet-detect"] = PANELS["science"]
PANELS["science-packet-challenge"] = (437, 6, list(objections.SOURCES))
PANELS["packet-scope-contrasts"] = (437, 6, [("scope-contrasts", i) for i in range(1, 9)])


def baseline(archive):
    reports = archive / "reports-1214"
    root, published = reports / INVENTORY, reports / "diagnostic-v3"
    manifest = read(root / "manifest.json")
    active = read(ACTIVE_MANIFEST)
    check_manifest(active)
    if (digest(active) != ACTIVE_SHA or digest(manifest) != BASE or manifest["active_manifest"] != ACTIVE_SHA
            or sha(published / "publication.json") != PUBLICATION):
        raise ValueError("unexpected benchmark or diagnostic inventory")
    publication = read(published / "publication.json")
    if (publication["pin"] != BASE or publication["qualification_credit"]
            or sha(published / "calls.csv") != publication["reports"]["calls.csv"]):
        raise ValueError("invalid baseline")
    with (published / "calls.csv").open() as stream:
        ids = {r["raw_id"] for r in csv.DictReader(stream) if r["raw_id"]}
    if len(ids) != 346:
        raise ValueError("incomplete prior response inventory")
    return root, manifest, ids


def originals(root, manifest, positions):
    if not positions or len(set(positions)) != len(positions):
        raise ValueError("one attempt per distinct case")
    batches = {}
    for block, position in positions:
        config = manifest["blocks"][block]["config"]
        if block not in batches:
            rel = block + "/messages.json"
            if sha(root / rel) != manifest["files"][rel]:
                raise ValueError("modified original messages")
            batch = read(root / rel)
            if digest(batch) != config["messages_sha256"] or set(batch) != set(config["case_order"]):
                raise ValueError("unexpected original cases")
            batches[block] = batch
        if not 1 <= position <= len(config["case_order"]):
            raise ValueError("invalid case position")
        case = config["case_order"][position - 1]
        user = batches[block][case]
        check_active_request([user])
        yield {"block": block, "position": position, "case": case, "original_sha256": digest(user)}, \
            Revision(check_packet(user), legacy=True)


def authored(root, positions):
    """Dispatch only the fixed unsealed lessons, in the same form as a persisted web brief."""
    block, = {block for block, _ in positions}
    bank, pin, count = AUTHORED[block]
    folder = root.parent / bank
    manifest = read(folder / "manifest.json")
    if digest(manifest) != pin or positions != [(block, i) for i in range(1, count + 1)]:
        raise ValueError("unexpected authored inventory or order")
    packets = read(folder / "packets.json")
    if digest(packets) != manifest["inputs"]:
        raise ValueError("changed transfer packets")
    for block, pos in positions:
        name = f"sample-{pos:02}"
        path = folder / "bundles" / name
        if sha(path / "bundle.json") != manifest["files"][f"bundles/{name}/bundle.json"]:
            raise ValueError("changed transfer bundle")
        rev = bind(read(path / "bundle.json"), path / "retrieval")
        if rev.packet != packets[name]:
            raise ValueError("transfer packet disagrees with source")
        yield {"block": block, "position": pos, "case": name, "original_sha256": rev.revision}, rev


def prepare(archive, tokenizer, panel):
    if panel in educational.PANELS:
        return educational.prepare(sys.modules[__name__], archive, tokenizer, panel)
    root, manifest, ids = baseline(archive)
    if panel == "authoring":
        jobs, renders, sources = {}, {}, {}
        for i, (ref, request, inputs) in enumerate(author.dispatches(archive, tokenizer), 1):
            label = f"draft-{i:03}"
            renders[label] = {**offline_render(tokenizer, request), "request_sha256": digest(request)}
            sources[label] = ref
            jobs[label] = (request, inputs)
        config = {"protocol": author.PROTOCOL, "panel": panel, "seed": 437, "model": MODEL,
                  "model_sha256": WEIGHTS, "preflight": author.PREFLIGHT, "implementation": implementation(),
                  "rubric_sha256": sha(RUBRIC.with_name("integrated-author-rubric.md")), "active_manifest": ACTIVE_SHA,
                  "retries": 0, "api_usd": 0, "max_calls": 17, "max_seconds": 18 * 3600, "qualification_credit": 0,
                  "checkpoint_calls": 18, "checkpoint_seconds": 4 * 3600}
        return {"config": config, "order": list(jobs), "renders": renders, "sources": sources}, jobs, ids
    seed, hours, positions = PANELS[panel]
    comparisons = panel == "science-relations"
    challenge = panel == "science-packet-challenge"
    detection_only = panel in {"science-packet-detect", "packet-scope-contrasts"} or challenge
    lesson_first = panel == "science-packet-lesson" or detection_only
    packet_evidence = panel == "science-packet" or lesson_first
    jobs, renders, sources = {}, {}, {}
    cases = authored(root, positions) if positions[0][0] in AUTHORED else originals(root, manifest, positions)
    for i, (ref, revision) in enumerate(cases, 1):
        label = f"review-{i:03}"
        messages = reviewer.messages(revision, comparisons=comparisons, packet_evidence=packet_evidence,
                                     lesson_first=lesson_first, detection_only=detection_only)
        locations = None
        if challenge:
            messages, locations = objections.inputs(archive, messages, ref, revision)
        schema = reviewer.schema_for(revision, comparisons=comparisons, packet_evidence=packet_evidence,
                                     detection_only=detection_only, locations=locations)
        request = body(messages, schema=schema, seed=seed)
        if any(Path(ref["case"]).name in m["content"] or label in m["content"] for m in messages):
            raise ValueError("exposed case label")
        renders[label] = {**offline_render(tokenizer, request), "request_sha256": digest(request)}
        sources[label] = {**ref, "revision": revision.revision}
        jobs[label] = (request, (revision, locations) if challenge else revision)
    if len({s["revision"] for s in sources.values()}) != len(positions):
        raise ValueError("duplicate brief in the panel")
    config = {"protocol": PROTOCOL, "panel": panel, "seed": seed, "model": MODEL, "model_sha256": WEIGHTS,
              "publication_sha256": PUBLICATION, "inventory": BASE, "implementation": implementation(),
              "rubric_sha256": sha(RUBRIC), "active_manifest": ACTIVE_SHA, "retries": 0, "api_usd": 0,
               "max_calls": len(positions), "max_seconds": hours * 3600, "qualification_credit": 0,
               "checkpoint_calls": 18, "checkpoint_seconds": 4 * 3600}
    if panel == "transfer":
        config["transfer"] = TRANSFER
    if comparisons:
        config["basis"] = "comparisons"
    if packet_evidence:
        config["evidence_policy"] = reviewer.PACKET
        config["packet_rubric_sha256"] = sha(RUBRIC.with_name("packet-evidence.md"))
    if lesson_first:
        config["lesson_first"] = True
        config["layout_rubric_sha256"] = sha(RUBRIC.with_name("packet-lesson.md"))
    if detection_only:
        config["detection_only"] = True
        config["detection_rubric_sha256"] = sha(RUBRIC.with_name("packet-detection.md"))
    if challenge:
        config["challenge"] = True
        config["challenge_rubric_sha256"] = sha(RUBRIC.with_name("packet-objections.md"))
    if panel == "packet-scope-contrasts":
        config["scope_contrasts"] = SCOPE_CONTRASTS
        config["scope_contrasts_rubric_sha256"] = sha(RUBRIC.with_name("packet-scope-contrasts.md"))
    inventory = {"config": config, "order": list(jobs), "renders": renders, "sources": sources}
    return inventory, jobs, ids


def request_order(inventory):
    return digest([inventory["renders"][name]["request_sha256"] for name in inventory["order"]])


def launch(archive, worker, inventory, *, live):
    pin, panel = digest(inventory), inventory["config"]["panel"]
    start, spec = (read(worker / name) for name in ("started.json", "launch.json"))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    base = Path(spec["cmd"][6])
    if (worker.parent != archive or worker.name != f"q8-1214-integrated-{panel}-{revision[:7]}"
            or spec["pid"] != int((worker / "worker.pid").read_text()) or spec["revision"] != revision
            or start["cmd"] != spec["cmd"] or spec["prior"] != "-" or start["prior"] != "-"
            or spec["cmd"][1:] != ["-B", "-u", "-m", "scripts.research_q8_integrated", "--root", str(base),
                                    "--out", str(base / "reviewer-v8" / worker.name / "panel"),
                                    "--panel", panel, "--pin", pin]):
        raise ValueError("launch differs from the frozen experiment")
    if live and (archive.parent.resolve() != base.resolve() or os.getppid() != spec["pid"]
                 or process_identity(spec["pid"]) != spec["identity"]):
        raise ValueError("unexpected live supervisor")
    return {"worker": worker.name, "revision": revision, "pin": pin, "inventory": inventory,
            "request_order_sha256": request_order(inventory),
            "launched": sha(worker / "launch.json"), "started": sha(worker / "started.json")}


def checked_model(archive, folder, config):
    model = read_session(folder, MODEL)
    mapping = check_mapping(folder, metadata(archive, INSTALL))
    worker = folder.parent.parent
    spec, env = read(worker / "launch.json"), read(folder / "environment.json")
    if (mapping["snapshots_sha256"] != SHARDS or digest(model) != WEIGHTS
            or env["revision"] != spec["revision"] or spec["identity"][0] != env["boot"]
            or env["started_epoch"] < read(worker / "started.json")["epoch"] or read(folder / "study.json") != config):
        raise ValueError("changed session identity, installation or configuration")
    return model


def boundary(config, calls, elapsed):
    return calls >= config["checkpoint_calls"] or elapsed >= config["checkpoint_seconds"]


def segment(archive, folder, inventory, jobs, tokenizer, budget, ids, sessions, *, live):
    """Execute once, then reproduce from bytes, with the same reservation and settlement checks."""
    config, order = inventory["config"], inventory["order"]
    before = budget.primary
    model = checked_model(archive, folder, config)
    start = read(folder / "environment.json")
    if live:
        identity = process_identity(live.runtime_pid)
        if model != live.identity:
            raise ValueError("different model on client and server")
        fresh(sessions, ids, {"boot": start["boot"], "pid": live.runtime_pid, "start": start["started_epoch"],
                              "end": time.time(), "runtime_sha256": sha(folder / "runtime.json")}, [])
    else:
        info = session_identity(folder)
        fresh(sessions, ids, info, [])
    audits = {}
    for i in range(before, len(order)):
        label = order[i]
        request, inputs = jobs[label]
        kind, render = authorize(inventory, i, label, request, tokenizer)
        entry = attempt(budget, folder, i, label, kind, request)
        reservation = folder / f"{i+1:03}.attempt.json"
        receipt = folder / f"{i+1:03}.receipt.json"
        if live:
            ensure_server(live, identity)
            first_write(reservation, entry)
            capture(live, label, request["messages"], schema=request["response_format"]["json_schema"]["schema"],
                    seed=config["seed"], expected={"rendered_sha256": render["prompt_sha256"],
                                                   "rendered_tokens": render["tokens"]})
            ensure_server(live, identity)
        elif read(reservation) != entry:
            raise ValueError("wrong or repeated reservation")
        event = settlement(folder, entry, request, model, tokenizer, render, ids,
                           retain_unscorable=config["protocol"] == educational.PROTOCOL)
        audit = event["audit"]
        audits[label] = audit
        ids.add(audit["raw_id"])
        message = read(folder / f"{label}.response.json")["choices"][0]["message"]
        final = message.get("content") or ""
        if config["protocol"] == author.PROTOCOL:
            decision = author.generation(inputs, final, execution=audit["execution"])
        elif config["protocol"] == educational.PROTOCOL:
            decision = reviewer.decide(inputs, final, execution=audit["execution"],
                                       packet_evidence=True, minimal=config["minimal"])
        else:
            revision, locations = inputs if config.get("challenge") else (inputs, None)
            decision = reviewer.decide(revision, final, execution=audit["execution"],
                                        comparisons=config.get("basis") == "comparisons",
                                        packet_evidence=config.get("evidence_policy") == reviewer.PACKET,
                                        detection_only=config.get("detection_only", False), locations=locations)
        decision_path = folder / (label + ".decision.json")
        event["decision_sha256"] = digest(decision)
        budget.settle(event)
        if live:
            first_write(decision_path, decision)
            first_write(receipt, event)
            print(label, "settled", round(budget.model_seconds, 3), flush=True)
        elif read(receipt) != event or read(decision_path) != decision:
            raise ValueError("changed settlement or decision")
        last = read(folder / f"{label}.json")["finished_epoch"]
        if boundary(config, len(audits), last - start["started_epoch"]):
            break
    return audits


def execute(archive, folder, inventory, jobs, tokenizer, budget, ids, sessions, *, monitor=safety):
    config = inventory["config"]
    remaining = config["max_seconds"] - max(budget.session_seconds, budget.model_seconds)
    finish = None
    try:
        with monitor(archive.parent, folder.with_suffix(".safety.jsonl"), remaining):
            with session(archive.parent, folder, MODEL) as call:
                finish = {"pid": call.runtime_pid, "process": process_identity(call.runtime_pid), "completed": False}
                first_write(folder / "study.json", config)
                tx = replace(budget)
                audits = segment(archive, folder, inventory, jobs, tokenizer, tx, set(ids), sessions, live=call)
                ensure_server(call, finish["process"])
                finish.update(completed=True, order=list(audits), budget=asdict(tx))
    finally:
        if finish is not None:
            finish["end_epoch"] = time.time()
            finish["stopped"] = process_identity(finish["pid"]) != finish["process"]
            first_write(folder / "finished.json", finish)


def verify_segment(folder, audits, budget):
    info, end, metrics = session_identity(folder), read(folder / "finished.json"), measure(folder)
    log = server_tasks(folder / "model.log", metrics["requests"], metrics["session_sha256"]["model.log"])
    check_sequence(metrics, audits)
    samples = [json.loads(line) for line in folder.with_suffix(".safety.jsonl").read_text().splitlines()]
    if (not samples or any(s["hazard"] or hazard(s, samples[0]) for s in samples)
            or not end["stopped"] or not end["completed"] or info["pid"] != end["pid"]
            or info["boot"] != end["process"][0] or end["order"] != list(audits) or log["issues"]
            or end["budget"] != asdict(budget) or not metrics["load_seconds"] or metrics["api_usd"]
            or any(len(list(folder.glob(f"*.{s}.json"))) != len(audits) for s in ("attempt", "receipt", "decision"))
            or any(not (info["start"] <= r["started"] < r["ended"] <= info["end"])
                   or r["memory"]["peak_process_swap_gib"] is None for r in metrics["requests"].values())):
        raise ValueError(f"incomplete execution chain: {log['issues']}")
    budget.close(info)
    return {"session": info, "log": log, "metrics": metrics, "safety": sha(folder.with_suffix(".safety.jsonl")),
            "peak_swap_kib": max(s.get("VmSwap", 0) for s in samples), "peak_temperature": max(
                s["temperature_c"] for s in samples), "order": list(audits)}


def run(archive, worker, prepared, tokenizer, *, live):
    inventory, jobs, prior = prepared
    config = inventory["config"]
    spec = launch(archive, worker, inventory, live=live)
    out = worker / "panel"
    if live:
        order = spec["request_order_sha256"]
        if order in FROZEN_REQUESTS:
            raise ValueError(f"these requests are reserved at {FROZEN_REQUESTS[order]}")
        out.mkdir()
        first_write(out / "experiment.json", spec)
        # A change to code, analysis or rubric alone must never buy another attempt.
        try:
            with (archive / f"integrated-{order}.reserved").open("x") as stream:
                print(worker.name, file=stream)
        except FileExistsError as error:
            raise ValueError("these ordered requests are already reserved") from error
    elif (read(out / "experiment.json") != spec or int((worker / "exit-code").read_text()) != 0
          or read(worker / "ended.json")["code"] != 0):
        raise ValueError("worker did not finish the specified workload")
    sessions, segments, ids = [], [], set(prior)
    budget = Budget(spec["pin"])
    while budget.primary < config["max_calls"]:
        folder = out / f"session-{len(sessions)+1:02}"
        if live:
            execute(archive, folder, inventory, jobs, tokenizer, budget, ids, sessions)
        audits = segment(archive, folder, inventory, jobs, tokenizer, budget, ids, sessions, live=None)
        report = verify_segment(folder, audits, budget)
        sessions.append(report["session"])
        segments.append(report)
        if max(budget.model_seconds, budget.session_seconds) > config["max_seconds"]:
            raise ValueError("experiment time limit exceeded")
    if (len(ids - prior) != len(jobs) or len(list(out.glob("session-*/"))) != len(sessions)
            or budget.conditional or budget.api_usd):
        raise ValueError("unexpected sessions, requests or spend")
    result = {"experiment_sha256": digest(spec), "segments": segments, "budget": asdict(budget),
              "qualification_credit": 0, "raw_ids": sorted(ids - prior)}
    if live:
        first_write(out / "complete.json", result)
    elif read(out / "complete.json") != result or sessions[-1]["end"] > read(worker / "ended.json")["epoch"]:
        raise ValueError("replay disagrees with published execution")
    print("verified", digest(result), asdict(budget), flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--root", type=Path)
    source.add_argument("--archive", type=Path)
    cli.add_argument("--panel", choices=(*PANELS, "authoring", *educational.PANELS), required=True)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--pin")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path)
    mode.add_argument("--audit")
    args = cli.parse_args()
    os.umask(0o077)
    archive = args.archive or args.root / "reviewer-v8"
    if args.out and (not args.root or args.tokenizer or args.out.name != "panel" or args.out.exists()
                     or args.out.parent.parent != archive):
        cli.error("use the workstation supervisor with a new output directory")
    tokenizer = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(archive)
    prepared = prepare(archive, tokenizer, args.panel)
    pin = digest(prepared[0])
    print("inventory", pin, {k: v["tokens"] for k, v in prepared[0]["renders"].items()}, flush=True)
    if (args.pin or args.out or args.audit) and pin != args.pin:
        cli.error("requires the exact prospectively frozen inventory")
    if args.out:
        with (archive / "integrated.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(archive, args.out.parent, prepared, tokenizer, live=True)
    elif args.audit:
        run(archive, archive / args.audit, prepared, tokenizer, live=False)


if __name__ == "__main__":
    main()
