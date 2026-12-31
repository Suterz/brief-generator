"""Continue the authenticated Phase B R4 decisions. Research only."""
import argparse
from contextlib import ExitStack
import fcntl
from functools import partial
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory

from analysis.integrated_consequences import original
from analysis.integrated_revisions import authenticated_key
from briefgen import reviewer_integrated as reviewer
from briefgen.contracts import canonical, digest, read
from briefgen.repair_budget import ENVIRONMENT_KEY, claim, ticket_history
from briefgen.review_bundle import bind
from briefgen.review_revision import Revision
from briefgen.runtime import process_identity, sha
from scripts import research_q8_educational as educational
from scripts import research_q8_integrated as study
from scripts.research_q8_diagnostic_inventory import index_files


ARCHIVED = "q8-1214-integrated-educational-r4-ca6232d"
ARCHIVE_PIN = "bf9c2594278e57feeb06aff358a4ab0fe300e1e648b66a10f171ebfad131358a"
CAMPAIGN = "r4-autonomous-v1"
ASSESSMENT = study.REPO / "benchmarks/educational-workflow-assessment-v1.md"
STAGES = {"folding": ((2,), 3 * 3600), "remaining": ((1, 4, 6, 7, 9, 12), 5 * 3600)}
REPLACEMENTS = {1: 8, 2: 3, 4: 1, 6: 1, 7: 3, 9: 1, 12: 1}


def seal(path, value):
    """Commit once, with durability across a workstation restart."""
    data = canonical(value) + b"\n"
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        try:
            os.link(temp, path)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != data:
                raise ValueError(f"changed continuation record: {path}")
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temp.unlink()


def prepare(archive, tokenizer, scratch):
    """Authenticate source artifacts separately from their original presentation."""
    worker = archive / ARCHIVED
    if digest(index_files(worker)) != ARCHIVE_PIN:
        raise ValueError("archived R4 execution index changed")
    root, manifest, prior = study.baseline(archive)
    complete = read(worker / "panel/complete.json")
    prior.update(complete["raw_ids"])
    captures = {path.name.split(".")[0]: path.parent
                for path in worker.glob("panel/session-*/review-*.response.json")}
    cases, inventory = {}, {}
    for position, (ref, revision) in enumerate(educational.panel_cases(study, archive, root, manifest), 1):
        label, block = f"review-{position:03}", ref["block"]
        variant = None
        if block in educational.BANKS:
            source = root.parent / educational.BANKS[block][0] / "bundles" / ref["case"]
            bundle, store = read(source / "bundle.json"), source / "retrieval"
        else:
            key = authenticated_key(root, manifest, block)[ref["case"]]
            folder = scratch / label
            folder.mkdir()
            if position == 1:
                source = archive.parent / read(study.ACTIVE_MANIFEST)[key["variant"]][key["topic"]]
                bundle, store = read(source / "bundle.json"), source / "retrieval"
                if digest(bundle) != key["bundle_sha256"]:
                    raise ValueError("changed source of the frozen printing variant")
                baseline = bind(bundle, store)
                variant = baseline.apply(baseline.revision, [{
                    "location": "conclusion[0]", "replacement": educational.EXPLICIT_PRINTING,
                }], packet_evidence=True)
            else:
                bundle, store = original(archive.parent, ref, revision, key, folder)
        native = bind(bundle, store, packet_evidence=True)
        native = Revision(variant["packet"]) if variant else native
        check_native(label, native, revision)
        folder = captures[label]
        request = educational.request_for(revision, 4)
        archived = read(folder / f"{label}.input.json")["request"]
        if request != archived:
            raise ValueError(f"{label}: archived R4 request differs")
        response = read(folder / f"{label}.response.json")
        final = response["choices"][0]["message"]["content"]
        decision = reviewer.decide(revision, final, execution=True, packet_evidence=True)
        if (decision != read(folder / f"{label}.decision.json") or response["id"] not in complete["raw_ids"]
                or len(decision["items"]) != REPLACEMENTS.get(position, 0)
                or decision["decision"] != ("material_correction" if position in REPLACEMENTS else "accept")):
            raise ValueError(f"{label}: original R4 decision differs")
        candidate = next_revision(revision, decision)
        record = {"bundle": digest(bundle), "archive_revision": revision.revision,
                  "archive_request": digest(request), "archive_response": response["id"],
                  "archive_decision": digest(decision), "archive_disposition": decision["decision"]}
        if candidate:
            native_copy = native.apply(native.revision, [row["submitted"] for row in decision["items"]],
                                       packet_evidence=True)
            check_native(label, Revision(native_copy["packet"]), candidate)
            request = educational.request_for(candidate, 4)
            render = study.offline_render(tokenizer, request)
            record.update(candidate=candidate.revision, next_request=digest(request), tokens=render["tokens"])
        inventory[label] = record
        cases[position] = (revision.revision, candidate)
    if len(cases) != 12 or len(complete["raw_ids"]) != 12:
        raise ValueError("incomplete R4 archive")
    return {"version": CAMPAIGN, "archive": ARCHIVE_PIN, "assessment": sha(ASSESSMENT),
            "model": study.WEIGHTS, "cases": inventory}, cases, prior


def check_native(label, native, presented):
    packet = dict(native.packet)
    if "web_sources" not in presented.packet:
        packet.pop("web_sources", None)
    packet["evidence_rule"] = presented.packet["evidence_rule"]
    if packet != presented.packet:
        raise ValueError(f"{label}: native bundle and archived presentation disagree")


def next_revision(revision, decision):
    if "candidate" not in decision:
        return None
    # The archived JSON preserves values, not insertion order. Apply again to
    # the ordered parent, including for newly captured decisions read from disk.
    applied = revision.apply(revision.revision, [row["submitted"] for row in decision["items"]],
                             packet_evidence=True)
    if applied != decision["candidate"]:
        raise ValueError("revision application differs from the recorded transaction")
    return Revision(applied["packet"])


def prior_gate(archive, pin, gate):
    if (not gate or set(gate) != {"worker", "report", "revision", "assessment", "scientifically_sound"}
            or Path(gate["worker"]).name != gate["worker"] or gate["scientifically_sound"] is not True
            or gate["assessment"] != sha(ASSESSMENT)):
        raise ValueError("Stage 2 requires an independent scientific clearance for Stage 1")
    report = read(archive / gate["worker"] / "panel/complete.json")
    case, = report["cases"].values()
    if (digest(report) != gate["report"] or report["pin"] != pin or report["stage"] != "folding"
            or case["status"] != "accept" or case["revision"] != gate["revision"] or report["release"]):
        raise ValueError("Stage 1 clearance differs from its authenticated terminal revision")
    return report


def one_review(archive, folder, name, revision, tokenizer, ids, sessions, remaining, *,
               live, seed=437, request=None):
    if request is None:
        request = educational.request_for(revision, 4, seed=seed)
    render = {**study.offline_render(tokenizer, request), "request_sha256": digest(request)}
    config = {"seed": seed, "protocol": educational.PROTOCOL, "minimal": False, "max_seconds": remaining,
              "checkpoint_calls": 1, "checkpoint_seconds": 4 * 3600}
    inventory = {"config": config, "order": [name], "renders": {name: render}}
    jobs = {name: (request, revision)}
    budget = study.Budget(digest(inventory))
    if live:
        study.execute(archive, folder, inventory, jobs, tokenizer, budget, ids, sessions,
                      monitor=partial(study.safety, fast=True))
    audits = study.segment(archive, folder, inventory, jobs, tokenizer, budget, ids, sessions, live=None)
    metrics = study.verify_segment(folder, audits, budget)
    sessions.append(metrics["session"])
    decision = read(folder / f"{name}.decision.json")
    metrics["budget"] = {"input": budget.prompt_tokens, "generated": budget.generated_tokens,
                         "known_reasoning": budget.reasoning_tokens, "model_seconds": budget.model_seconds,
                         "serving_seconds": budget.session_seconds, "api_usd": budget.api_usd}
    return decision, metrics


def trajectory(state, position, original_sha, revision, review, *, write, campaign=CAMPAIGN, fresh=False):
    """Replay exact decisions; reserve before serving. The ledger operation is idempotent."""
    if write:
        state.mkdir(exist_ok=True)
    ledger = state / "repair.sqlite3"
    policy = {"limit": 3, "ledger": str(ledger)}
    owner = f"{campaign}/case-{position:02}"
    expected = []

    def ticket(operation, number):
        expected.append(digest([number, owner, operation, number]))
        if write and claim(ledger, owner, operation, number) != number:
            raise ValueError("repair allowance changed")
        history = ticket_history(policy)
        if history[:len(expected)] != expected:
            raise ValueError("repair ticket history changed")

    if fresh:
        if revision.revision != original_sha:
            raise ValueError("fresh trajectory must start at its original")
    else:
        ticket("archived_r4_correction", 1)
    seen = {original_sha, revision.revision}
    rows = []
    for number in range(1 if fresh else 2, 5):
        name = f"case-{position:02}-review-{number:02}"
        decision, metrics = review(name, revision)
        status = decision["decision"]
        candidate = next_revision(revision, decision)
        row = {"review": name, "revision": revision.revision, "decision": digest(decision),
               "status": status, **metrics}
        rows.append(row)
        if candidate is None:
            break
        if candidate.revision in seen:
            status = "repeated_revision"
            break
        if number == 4:
            status = "resource_limit_reached"
            break
        ticket("integrated_revision", number)
        row.update(ticket=number, candidate=candidate.revision)
        seen.add(candidate.revision)
        revision = candidate
    if ticket_history(policy) != expected:
        raise ValueError("unexpected repair tickets")
    return {"status": status, "revision": revision.revision, "reviews": rows, "repairs": len(expected)}


def run(archive, worker, stage, pin, cases, prior, tokenizer, *, live, gate=None):
    positions, allowance = STAGES[stage]
    prior_report = prior_gate(archive, pin, gate) if stage == "remaining" else None
    ids, sessions = set(prior), []
    if prior_report:
        run(archive, archive / gate["worker"], "folding", pin, cases, prior, tokenizer, live=False)
        sessions.extend(prior_report["sessions"])
        ids.update(prior_report["raw_ids"])
    start_ids = set(ids)
    state = archive / CAMPAIGN / stage
    if live:
        state.mkdir(parents=True, exist_ok=True)
        (worker / "panel").mkdir(exist_ok=True)
        seal(state / "experiment.json", {"pin": pin, "stage": stage, "gate": gate})
    if read(state / "experiment.json") != {"pin": pin, "stage": stage, "gate": gate}:
        raise ValueError("stage was reserved with a different authorization")
    spent = 0.0

    def review(name, revision):
        nonlocal spent
        path = state / f"{name}.json"
        request = educational.request_for(revision, 4)
        expected = {"revision": revision.revision, "request": digest(request)}
        dispatch = not path.exists() and live
        if dispatch:
            if allowance - spent <= 30:
                raise ValueError("stage serving budget exhausted")
            if subprocess.check_output(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                                       text=True, timeout=10).strip():
                raise ValueError("expected an idle GPU at the session boundary")
            seal(path, {**expected, "worker": worker.name})
        entry = read(path)
        owner = entry.get("worker")
        if (not isinstance(owner, str) or not owner.startswith("q8-1214-r4-") or Path(owner).name != owner
                or entry != {**expected, "worker": owner}):
            raise ValueError("changed continuation reservation")
        folder = archive / owner / "panel" / name
        if not dispatch and not (folder / "finished.json").is_file():
            raise ValueError(f"{name}: interrupted reservation retained; no redispatch")
        decision, metrics = one_review(archive, folder, name, revision, tokenizer, ids, sessions,
                                       allowance - spent, live=dispatch)
        spent += metrics["budget"]["serving_seconds"]
        if spent > allowance:
            raise ValueError("stage serving budget exceeded")
        return decision, {"worker": entry["worker"], **metrics}

    results = {}
    for position in positions:
        label = f"review-{position:03}"
        results[label] = trajectory(state / label, position, *cases[position], review, write=live)
        if results[label]["status"] != "accept":
            break
    report = {"stage": stage, "pin": pin, "gate": gate, "cases": results,
              "undispatched": [f"review-{p:03}" for p in positions if f"review-{p:03}" not in results],
              "sessions": sessions, "raw_ids": sorted(ids - start_ids), "serving_seconds": spent,
              "release": False, "qualification_credit": 0}
    if live:
        seal(worker / "panel/complete.json", report)
    elif read(worker / "panel/complete.json") != report:
        raise ValueError("published stage does not reproduce")
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--root", type=Path)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--stage", choices=STAGES)
    cli.add_argument("--pin")
    cli.add_argument("--gate", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--audit")
    args = cli.parse_args()
    os.umask(0o077)
    archive = (args.archive or args.root / "reviewer-v8").resolve()
    tokenizer = study.upstream(args.tokenizer) if args.tokenizer else study.station_tokenizer(archive)
    with TemporaryDirectory(prefix="r4-replay-") as temp:
        inventory, cases, prior = prepare(archive, tokenizer, Path(temp))
    pin = digest(inventory)
    if not (args.out or args.audit):
        print(canonical({"pin": pin, **inventory}).decode())
        return
    if not args.stage or pin != args.pin or ENVIRONMENT_KEY in os.environ or "BRIEFGEN_REPAIR_LIMIT" in os.environ:
        cli.error("requires the frozen stage, inventory pin and isolated three-ticket ledgers")
    gate = read(args.gate) if args.gate else None
    if args.audit:
        if args.out or Path(args.audit).name != args.audit:
            cli.error("use a recorded worker name")
        result = run(archive, archive / args.audit, args.stage, pin, cases, prior, tokenizer, live=False, gate=gate)
    else:
        out = args.out.resolve()
        launch = read(out.parent / "launch.json")
        if (not args.root or args.tokenizer or out.name != "panel" or out.parent.parent != archive
                or launch["pid"] != os.getppid() or launch["identity"] != process_identity(os.getppid())
                or launch["cmd"] != read(out.parent / "started.json")["cmd"]):
            cli.error("live execution requires the detached workstation supervisor")
        with ExitStack() as locks:
            for name in ("integrated.lock", "diagnostic-v3.lock"):
                lock = locks.enter_context((archive / name).open("a"))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = run(archive, out.parent, args.stage, pin, cases, prior, tokenizer, live=True, gate=gate)
    print("verified", digest(result), {k: v["status"] for k, v in result["cases"].items()}, flush=True)


if __name__ == "__main__":
    main()
