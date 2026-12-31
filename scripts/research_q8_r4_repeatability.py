"""Fresh Stage A runs, using the unchanged R4 review and detached workstation."""
import argparse
from contextlib import ExitStack
import fcntl
import math
import os
from pathlib import Path
import re
import subprocess

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import process_identity, sha
from scripts import research_q8_educational as educational
from scripts import research_q8_integrated as study
from scripts import research_q8_r4_continuation as continuation
from scripts.research_q8_diagnostic_inventory import index_files


CAMPAIGN = "r4-repeatability-v4"
ASSESSMENT = study.REPO / "benchmarks/r4-repeatability-assessment.md"
POLICY = "7da8648768d4aa9a7036917a9691b8b30306d20b00f49b7436ff8a561dba2df6"
PANELS = ((437, False), (1437, True), (2437, False),
          (437, True), (1437, False), (2437, True))
ORDER = (2, 11, 1, 8, 6, 10, 7, 9, 5, 4, 3, 12)
FIRST_SECONDS = 8 * 3600
TOTAL_SECONDS = 48 * 3600
DIAGNOSTIC = 7
DIAGNOSTIC_ORDER = (5, 13, 1, 14, 7, 15, 2)
DIAGNOSTIC_SECONDS = 6 * 3600
INTERVENTION = (
    "Read an ordinary method as the method in context unless the lesson actually claims it is universal. "
    "Leave sound teaching alone; do not add an optional exception just because the source mentions it. "
    "Before submitting each replacement or accepting a revision, check what the learner would infer from the "
    "exact wording in context, including implied conditions, sequence and which events occur together. "
    "Omit new detail that is unnecessary or does not follow from the record and stated conditions."
)
OBLIGATIONS = {1: ["01"], 2: ["02a", "02b"], 4: ["04"], 6: ["06"], 9: ["09"], 12: ["12"], 13: ["13"]}
BASELINE_WORKER = "q8-1214-r4-repeat-a01-b97ebfd"
BASELINE_REPORT = "8f307efa1a5eb97067dae99f6325af23b9e904cfd8b84f91740bd22ebd11b687"
BASELINE_READING = "02f0b73a7993fe3102cd29b96ede829b7e45702aae01f83dfc43231082080c16"
SHARING_WORKER = "q8-1214-r4-repeat-s1-e470054"
SHARING_REPORT = "84bff351a6e4fd6481de6539deda0dc99dbea8b9c4aab0b9f6ef753dbfdd4345"
SHARING_READING = "0f483b5a8deae4b4b38048975113416fefcf7392f616ca3d09e2d6f9612dfebd"
PRIOR_PANELS = {
    BASELINE_WORKER: ("r4-repeatability-v2/panel-01", BASELINE_REPORT, BASELINE_READING,
                      "f3f88a1b89fdfa025c78e861ed37980755d83c02a5ff2deb5fcd5fd5079d8fcb"),
    SHARING_WORKER: ("r4-repeatability-v3/panel-07", SHARING_REPORT, SHARING_READING,
                     "b6bb36ca855b37bb31179abed651bf9d4f692de15f6bb6060f2d1a41e4724a46"),
}
TRANSFER = "3f7a92b9c873670b04bddd7f2d37f2ffcb0c1ce2e521d66ab08e14e37b1eaac2"
PREFLIGHT_STOP = {
    "q8-1214-r4-repeat-a01-b19cd98": "bcc5ce1de9a5b1fa7ffe1cd475ee3faf3656b92feee20207fe7f61ed8d680ff4",
    "r4-repeatability-v1": "2f862fbbc457eafbbb9ce4a22b04be4895fad0852d3d921aaad68d696d359b2d",
}
WORKERS = {
    continuation.ARCHIVED: "3cf8676f4abe2ec83bdf8364c48ed9a21900273505da17ab46732de523ff2094",
    "q8-1214-r4-folding-0625691": "585c28601e34f4eb575633121acfe38c4aeecff368b71aa7c1c590657e517426",
    "q8-1214-r4-remaining-0625691": "06e7c57c9e1b08d0f02a83ddf008309dd342f9dd0b08ce7334983daeefa1129a",
}


def panel_order(number):
    if number == DIAGNOSTIC:
        return 437, DIAGNOSTIC_ORDER
    seed, reverse = PANELS[number - 1]
    return seed, ORDER[::-1] if reverse else ORDER


def prior_startup(archive):
    """Charge the audited pre-dispatch stop; never reopen its reservation."""
    if {name: digest(index_files(archive / name)) for name in PREFLIGHT_STOP} != PREFLIGHT_STOP:
        raise ValueError("original Stage A preflight stop changed")
    worker = archive / "q8-1214-r4-repeat-a01-b19cd98"
    elapsed = read(worker / "exit.json")["ended"] - read(worker / "launch.json")["started"]
    return math.ceil(elapsed)


def request_for(revision, seed):
    request = educational.request_for(revision, 4, seed=seed)
    messages = request["messages"]
    messages[0]["content"] = f"{INTERVENTION}\n\n{messages[0]['content']}"
    return request


def prior_panels(archive, ids):
    reports = []
    for name, (journal, report_pin, reading_pin, worker_pin) in PRIOR_PANELS.items():
        worker, state = archive / name, archive / journal
        report = read(worker / "panel/complete.json")
        if (digest(report) != report_pin or report != read(state / "complete.json")
                or digest(read(state / "assessment.json")) != reading_pin or ids.intersection(report["raw_ids"])
                or digest(index_files(worker)) != worker_pin):
            raise ValueError(f"{name}: prior result or scientific assessment changed")
        ids.update(report["raw_ids"])
        reports.append(report)
    return reports


def preflight(archive, tokenizer):
    from hashlib import sha256

    if sha256(educational.policy(4).encode()).hexdigest() != POLICY:
        raise ValueError("the reference R4 instructions changed")
    root, manifest, ids = study.baseline(archive)
    for name, pin in WORKERS.items():
        report = read(archive / name / "panel/complete.json")
        if digest(report) != pin or ids.intersection(report["raw_ids"]):
            raise ValueError("changed historical receipt or repeated identity")
        ids.update(report["raw_ids"])
    earlier = prior_panels(archive, ids)
    first = archive / continuation.ARCHIVED / "panel/session-01"
    cases, entries = {}, {}
    for number, (_, revision) in enumerate(educational.panel_cases(study, archive, root, manifest), 1):
        label = f"review-{number:03}"
        baseline = educational.request_for(revision, 4)
        if baseline != read(first / f"{label}.input.json")["request"]:
            raise ValueError(f"{label}: original R4 request does not reproduce")
        requests = {}
        for seed in sorted({seed for seed, _ in PANELS}):
            request = request_for(revision, seed)
            expected_messages = [{"role": "system", "content": f"{INTERVENTION}\n\n{educational.policy(4)}"},
                                 baseline["messages"][1]]
            if request != {**baseline, "seed": seed, "messages": expected_messages}:
                raise ValueError("replicate changes more than the registered instruction and seed")
            requests[str(seed)] = {"request": digest(request), **study.offline_render(tokenizer, request)}
        cases[number] = revision
        entries[label] = {"revision": revision.revision, "requests": requests}
    if len(cases) != 12 or len({r.revision for r in cases.values()}) != 12:
        raise ValueError("expected twelve distinct original revisions")
    refs = [("scope-contrasts", pos) for pos in range(1, 9)]
    bank = [revision for _, revision in study.authored(root, refs)]
    for number, offset in ((13, 0), (14, 1), (15, 7)):
        revision = bank[offset]
        cases[number] = revision
        request = request_for(revision, 437)
        entries[f"review-{number:03}"] = {"revision": revision.revision, "requests": {"437": {
            "request": digest(request), **study.offline_render(tokenizer, request)}}}
    spec = {"campaign": CAMPAIGN, "assessment": sha(ASSESSMENT), "policy": POLICY,
            "candidate": "R4-replacement-scope/1", "intervention": INTERVENTION,
            "prior_panels": PRIOR_PANELS,
            "prior_seconds": sum(report["budget"]["serving_seconds"] for report in earlier),
            "model": study.WEIGHTS, "implementation": study.implementation(),
            "historical": WORKERS, "cases": entries,
            "startup_stop": PREFLIGHT_STOP, "startup_seconds": prior_startup(archive),
            "panels": [panel_order(n) for n in range(1, 7)],
            "diagnostic": {"seed": 437, "order": DIAGNOSTIC_ORDER, "bank": TRANSFER,
                           "seconds": DIAGNOSTIC_SECONDS},
            "first_seconds": FIRST_SECONDS, "total_seconds": TOTAL_SECONDS, "retries": 0,
            "release": False, "qualification_credit": 0}
    return spec, cases, ids


def grade(report, reading):
    """Bind independent readings to the complete, replayed evidence."""
    if (set(reading) != {"report", "assessment", "reader", "cases"}
            or reading["report"] != digest(report) or reading["assessment"] != sha(ASSESSMENT)
            or not isinstance(reading["reader"], str) or not reading["reader"].strip()
            or set(reading["cases"]) != set(report["cases"])):
        raise ValueError("scientific reading does not bind to the panel")
    expected = set(panel_order(report["panel"])[1])
    passed = set(report["cases"]) == {f"case-{n:02}" for n in expected}
    for label, row in report["cases"].items():
        note = reading["cases"][label]
        obligations = OBLIGATIONS.get(int(label.rsplit("-", 1)[1]), [])
        if (set(note) != {"revision", "sound", "basis", "obligations", "reviews", "false_acceptance"}
                or note["revision"] != row["revision"] or set(note["obligations"]) != set(obligations)
                or type(note["sound"]) is not bool or type(note["false_acceptance"]) is not bool
                or not isinstance(note["basis"], str) or not note["basis"].strip()
                or len(note["reviews"]) != len(row["reviews"])):
            raise ValueError(f"{label}: incomplete or stale terminal reading")
        for issue in note["obligations"].values():
            if (set(issue) != {"recognized", "localized", "proposed", "applied", "resolved"}
                    or any(type(flag) is not bool for flag in issue.values())):
                raise ValueError(f"{label}: malformed defect assessment")
        for observed, original in zip(note["reviews"], row["reviews"], strict=True):
            if (set(observed) != {"decision", "consequential_proposal", "consequential_regression",
                                 "fabricated_evidence", "notes"}
                    or observed["decision"] != original["decision"]
                    or any(type(observed[field]) is not bool for field in
                           ("consequential_proposal", "consequential_regression", "fabricated_evidence"))
                    or not isinstance(observed["notes"], str) or not observed["notes"].strip()):
                raise ValueError(f"{label}: incomplete or stale review reading")
        passed &= (row["status"] == "accept" and note["sound"] and not note["false_acceptance"]
                   and all(issue["resolved"] for issue in note["obligations"].values())
                   and not any(review["consequential_regression"] or review["fabricated_evidence"]
                               or (report["panel"] == DIAGNOSTIC and review["consequential_proposal"])
                               for review in note["reviews"]))
    return {"report": digest(report), "reading": digest(reading), "passed": passed}


def panel(archive, state, worker, number, pin, cases, tokenizer, ids, sessions, earlier, *, live,
          campaign=CAMPAIGN, build_request=None, registration=None):
    build_request = build_request or request_for
    seed, order = panel_order(number) if registration is None else registration
    accum = {"input": 0, "generated": 0, "known_reasoning": 0, "model_seconds": 0.0,
             "serving_seconds": 0.0, "api_usd": 0}
    stage_limit = DIAGNOSTIC_SECONDS if number == DIAGNOSTIC else FIRST_SECONDS if number == 1 else TOTAL_SECONDS
    limit = min(stage_limit, TOTAL_SECONDS - earlier)
    before = set(ids)
    if live:
        state.mkdir(parents=True, exist_ok=True)

    def review(name, revision):
        request = build_request(revision, seed)
        remaining = limit - accum["serving_seconds"]
        path = state / f"{name}.json"
        dispatch = live and not path.exists()
        expected = {"request": digest(request), "revision": revision.revision, "pin": pin,
                    "panel": number, "seed": seed, "remaining": remaining}
        if dispatch:
            if remaining <= 30:
                raise RuntimeError("authorized serving budget exhausted")
            study.offline_render(tokenizer, request)
            if subprocess.check_output(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                                       timeout=10, text=True).strip():
                raise RuntimeError("expected an idle GPU before reservation")
            continuation.seal(path, {**expected, "worker": worker.name})
        entry = read(path)
        owner = entry.get("worker")
        if (not isinstance(owner, str) or not re.fullmatch(r"q8-1214-r4-repeat-[a-z0-9-]+", owner)
                or entry != {**expected, "worker": owner}):
            raise ValueError(f"{name}: changed review reservation")
        folder = archive / owner / "panel" / name
        if not dispatch and (not (folder / "finished.json").is_file() or
                             not read(folder / "finished.json")["completed"]):
            raise RuntimeError(f"{name}: uncertain reservation retained; no redispatch")
        decision, metrics = continuation.one_review(archive, folder, name, revision, tokenizer, ids, sessions,
                                                    remaining, live=dispatch, seed=seed, request=request)
        for key, value in metrics["budget"].items():
            accum[key] += value
        if accum["serving_seconds"] > limit:
            raise RuntimeError("authorized serving budget exceeded")
        return decision, {"worker": owner, **metrics}

    results = {}
    for position in order:
        original = cases[position]
        result = continuation.trajectory(state / f"case-{position:02}", position, original.revision,
                                         original, review, write=live, fresh=True,
                                         campaign=f"{campaign}/panel-{number:02}")
        results[f"case-{position:02}"] = result
    return {"pin": pin, "panel": number, "seed": seed, "order": list(order), "cases": results,
            "raw_ids": sorted(ids - before), "budget": accum, "earlier_serving_seconds": earlier,
            "release": False, "qualification_credit": 0}


def run(archive, spec, cases, ids, tokenizer, number, *, worker=None):
    pin = digest(spec)
    root = archive / CAMPAIGN
    live = worker is not None
    if live:
        root.mkdir(exist_ok=True)
        continuation.seal(root / "experiment.json", spec)
    if digest(read(root / "experiment.json")) != pin:
        raise ValueError("changed campaign specification")
    reports = [read(archive / name / "panel/complete.json") for name in PRIOR_PANELS]
    sessions = [row["session"] for report in reports for label in report["order"] for row in
                report["cases"][f"case-{label:02}"]["reviews"]]
    earlier = spec["startup_seconds"] + spec["prior_seconds"]
    sequence = [DIAGNOSTIC, *range(1, number + 1)] if number != DIAGNOSTIC else [DIAGNOSTIC]
    for n in sequence:
        state = root / f"panel-{n:02}"
        dispatch = live and n == number
        if dispatch and (state / "complete.json").exists():
            raise ValueError("panel already completed; audit it instead")
        report = panel(archive, state, worker, n, pin, cases, tokenizer, ids, sessions, earlier, live=dispatch)
        if dispatch:
            continuation.seal(state / "complete.json", report)
            continuation.seal(worker / "panel/complete.json", report)
        elif read(state / "complete.json") != report:
            raise ValueError("panel does not reproduce")
        if n != number:
            reading = read(state / "assessment.json")
            if not grade(report, reading)["passed"]:
                raise ValueError(f"panel {n} has no passing independent assessment")
        earlier += report["budget"]["serving_seconds"]
    return report


def worker_check(archive, out, major, pin, module="scripts.research_q8_r4_repeatability"):
    worker = out.parent
    launch = read(worker / "launch.json")
    started = read(worker / "started.json")
    cmd = launch["cmd"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=study.REPO, text=True).strip()
    if (worker.parent != archive or not re.fullmatch(r"q8-1214-r4-repeat-[a-z0-9-]+", worker.name)
            or out.name != "panel" or launch["pid"] != os.getppid()
            or launch["identity"] != process_identity(os.getppid()) or launch["revision"] != commit
            or started != {"epoch": launch["started"], "cmd": cmd, "prior": "-"}
            or cmd[1:] != ["-B", "-u", "-m", module,
                           "--root", str(archive.parent), "--out", str(out),
                           "--panel", str(major), "--pin", pin]):
        raise ValueError("live review requires the authenticated detached supervisor")
    return worker


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--root", type=Path)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--panel", type=int, choices=range(1, 8))
    cli.add_argument("--pin")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path)
    mode.add_argument("--audit", action="store_true")
    mode.add_argument("--assess", type=Path)
    args = cli.parse_args()
    os.umask(0o077)
    archive = (args.archive or args.root / "reviewer-v8").resolve()
    tokenizer = study.upstream(args.tokenizer) if args.tokenizer else study.station_tokenizer(archive)
    spec, cases, ids = preflight(archive, tokenizer)
    pin = digest(spec)
    if not (args.out or args.audit or args.assess):
        print(canonical({"pin": pin, "spec": spec}).decode())
        return
    if not args.panel or args.pin != pin:
        cli.error("requires registered panel and exact inventory pin")
    if args.out:
        if not args.root or args.tokenizer or {"BRIEFGEN_REPAIR_LIMIT", "BRIEFGEN_REPAIR_LEDGER"} & os.environ.keys():
            cli.error("live review requires workstation inputs and the unchanged isolated budget")
        worker = worker_check(archive, args.out.resolve(), args.panel, pin)
        with ExitStack() as locks:
            for name in ("integrated.lock", "diagnostic-v3.lock"):
                lock = locks.enter_context((archive / name).open("a"))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            args.out.mkdir()
            report = run(archive, spec, cases, ids, tokenizer, args.panel, worker=worker)
    else:
        report = run(archive, spec, cases, ids, tokenizer, args.panel)
        if args.assess:
            reading = read(args.assess)
            result = grade(report, reading)
            state = archive / CAMPAIGN / f"panel-{args.panel:02}"
            continuation.seal(state / "assessment.json", reading)
            print(canonical(result).decode())
            return
    print("verified", digest(report), report["budget"], flush=True)


if __name__ == "__main__":
    main()
