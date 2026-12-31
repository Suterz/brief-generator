"""Prospective Stage A: unchanged R4; two independent readings per panel."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path

from analysis import educational_severity
from analysis.r4_repeatability import copies, finals
from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts import research_q8_r4_repeatability as repeat


CAMPAIGN = "r4-repeatability-educational-v1"
MODULE = "scripts.research_q8_r4_educational"
STUDY = repeat.study
POLICY = STUDY.REPO / "skills/evaluate/educational-severity/v1/SKILL.md"
REFERENCE = STUDY.REPO / "benchmarks/r4-repeatability-educational-v1.md"
CALIBRATION = STUDY.REPO / "agent-context/r4-educational-calibration.md"
DIAGNOSTIC_WORKER = "q8-1214-r4-repeat-s2-24ec359"
DIAGNOSTIC_PIN = "592ba49155eeaaba5548c8255df7d982f8c0d70c8c95d28ddeafc17d3ce75e64"
FIRST_INVENTORY = "3c628936e82cf5955e80b721b23b6fff039d401d0e67c4837c154c00a3177c9f"
FIRST_IMPLEMENTATION = "5a16088a62b670edf541a3d0b2b11b7b350ee322bb15db0dbce0a92165b75582"
OBLIGATIONS = {f"case-{n:02}": ids for n, ids in repeat.OBLIGATIONS.items()}


def request_for(revision, seed):
    return repeat.educational.request_for(revision, 4, seed=seed)


def read_diagnostic(archive, tokenizer):
    rebuilt, originals, ids = repeat.preflight(archive, tokenizer)
    root = archive / repeat.CAMPAIGN
    frozen = read(root / "experiment.json")
    if (digest(frozen) != DIAGNOSTIC_PIN
            or digest({**rebuilt, "implementation": frozen["implementation"]}) != DIAGNOSTIC_PIN):
        raise ValueError("the settled diagnostic inventory does not reproduce")
    report = repeat.run(archive, frozen, originals, ids, tokenizer, repeat.DIAGNOSTIC)
    return report, originals, ids


def preflight(archive, tokenizer):
    report, originals, ids = read_diagnostic(archive, tokenizer)
    worker = archive / DIAGNOSTIC_WORKER
    state = archive / repeat.CAMPAIGN / "panel-07"
    if read(worker / "exit.json")["code"] != 0 or read(worker / "panel/complete.json") != report:
        raise ValueError("the diagnostic has no authenticated completion")
    strict = repeat.grade(report, read(state / "assessment.json"))
    revised = educational_severity.grade(
        report, read(archive / "r4-second-intervention-educational-v1.json"),
        policy=sha(POLICY), reference=sha(REFERENCE), obligations=OBLIGATIONS,
        expected=[f"case-{n:02}" for n in repeat.DIAGNOSTIC_ORDER],
    )
    archived = [read(archive / name / "panel/complete.json") for name in repeat.PRIOR_PANELS]
    reports = [*archived, report]
    sessions = [row["session"] for history in reports for case in history["cases"].values()
                for row in case["reviews"]]
    baseline = read(archive / "r4-repeatability-v2/experiment.json")
    if digest(baseline) != archived[0]["pin"]:
        raise ValueError("the original Stage A baseline inventory changed")
    reference_cases = baseline["cases"]
    cases = {}
    for number in repeat.ORDER:
        revision = originals[number]
        label = f"review-{number:03}"
        expected = reference_cases[label]
        if revision.revision != expected["revision"]:
            raise ValueError(f"{label}: changed original revision")
        requests = {}
        for seed, _ in repeat.PANELS[:3]:
            request = request_for(revision, seed)
            requests[str(seed)] = {"request": digest(request), **STUDY.offline_render(tokenizer, request)}
        if requests != expected["requests"]:
            raise ValueError(f"{label}: original R4 request or rendering changed")
        cases[label] = expected
    spec = {
        "campaign": CAMPAIGN, "model": STUDY.WEIGHTS, "reviewer_policy": repeat.POLICY,
        "implementation": FIRST_IMPLEMENTATION,
        "scorer": sha(Path(educational_severity.__file__)), "policy": sha(POLICY),
        "reference": sha(REFERENCE), "strict": sha(repeat.ASSESSMENT),
        "calibration": sha(CALIBRATION), "diagnostic": {"strict": strict, "educational": revised},
        "baseline_inventory": digest(baseline), "cases": cases,
        "panels": [repeat.panel_order(n) for n in range(1, 7)],
        "earlier_seconds": report["earlier_serving_seconds"] + report["budget"]["serving_seconds"],
        "first_seconds": repeat.FIRST_SECONDS, "total_seconds": repeat.TOTAL_SECONDS,
        "repairs": 3, "retries": 0, "release": False,
    }
    spec = json.loads(canonical(spec))
    if digest(spec) != FIRST_INVENTORY:
        raise ValueError("the original prospective inventory no longer reproduces")
    collection = {"campaign": CAMPAIGN, "original_inventory": FIRST_INVENTORY,
                  "implementation": STUDY.implementation(), "progression": "verified-execution",
                  "panels": [2, 3, 4, 5, 6]}
    return spec, collection, originals, ids, sessions


def grade(report, reading, spec):
    return educational_severity.grade(
        report, reading, policy=spec["policy"], reference=spec["reference"],
        expected=[f"case-{n:02}" for n in repeat.panel_order(report["panel"])[1]],
        obligations=OBLIGATIONS,
    )


def both_grades(report, reading, spec):
    if set(reading) != {"strict", "educational"} or spec["strict"] != sha(repeat.ASSESSMENT):
        raise ValueError("expected both independent readings and the frozen strict comparator")
    strict = repeat.grade(report, reading["strict"])
    return {"strict": {**strict, "sound": sum(case["sound"] for case in reading["strict"]["cases"].values())},
            "educational": grade(report, reading["educational"], spec)}


def run(archive, spec, collection, originals, ids, sessions, tokenizer, number, *, worker=None):
    pin = digest(collection)
    root = archive / CAMPAIGN
    if read(root / "experiment.json") != spec:
        raise ValueError("changed campaign specification")
    control = root / "collection.json"
    if worker:
        if number not in collection["panels"]:
            raise ValueError("the collection amendment cannot dispatch panel 1 again")
        repeat.continuation.seal(control, collection)
    if (number > 1 or control.exists()) and read(control) != collection:
        raise ValueError("changed collection amendment")
    earlier = spec["earlier_seconds"]
    for n in range(1, number + 1):
        state = root / f"panel-{n:02}"
        dispatch = worker is not None and n == number
        if dispatch and (state / "complete.json").exists():
            raise ValueError("panel already completed; audit it instead")
        panel_pin = FIRST_INVENTORY if n == 1 else pin
        report = repeat.panel(archive, state, worker, n, panel_pin, originals, tokenizer, ids, sessions,
                              earlier, live=dispatch, campaign=CAMPAIGN, build_request=request_for)
        if dispatch:
            repeat.continuation.seal(state / "complete.json", report)
            repeat.continuation.seal(worker / "panel/complete.json", report)
        elif read(state / "complete.json") != report:
            raise ValueError("panel does not reproduce")
        # Readings are offline artifacts. A failed scientific/educational
        # result remains part of the sample; receipt replay still gates dispatch.
        earlier += report["budget"]["serving_seconds"]
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--root", type=Path)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--panel", type=int, choices=range(1, 7))
    cli.add_argument("--pin")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--out", type=Path)
    modes.add_argument("--assess", type=Path)
    modes.add_argument("--read", choices=("finals", "copies", "terminal", "score"))
    args = cli.parse_args()
    os.umask(0o077)
    archive = (args.archive or args.root / "reviewer-v8").resolve()
    tokenizer = STUDY.upstream(args.tokenizer) if args.tokenizer else STUDY.station_tokenizer(archive)
    spec, collection, originals, ids, sessions = preflight(archive, tokenizer)
    pin = digest(collection)
    if not (args.out or args.assess or args.read):
        print(canonical({"pin": pin, "collection": collection, "spec": spec}).decode())
        return
    if not args.panel or args.pin != pin:
        cli.error("requires a registered panel and exact inventory pin")
    state = archive / CAMPAIGN / f"panel-{args.panel:02}"
    if args.out:
        if args.panel not in collection["panels"]:
            cli.error("the collection amendment dispatches panels 2–6 only")
        if not args.root or args.tokenizer or {"BRIEFGEN_REPAIR_LIMIT", "BRIEFGEN_REPAIR_LEDGER"} & os.environ.keys():
            cli.error("live review requires workstation inputs and the unchanged isolated budget")
        worker = repeat.worker_check(archive, args.out.resolve(), args.panel, pin, MODULE)
        with ExitStack() as locks:
            for name in ("integrated.lock", "diagnostic-v3.lock"):
                lock = locks.enter_context((archive / name).open("a"))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            args.out.mkdir()
            report = run(archive, spec, collection, originals, ids, sessions, tokenizer, args.panel, worker=worker)
        print("verified", digest(report), report["budget"], flush=True)
        return
    report = run(archive, spec, collection, originals, ids, sessions, tokenizer, args.panel)
    if args.assess or args.read == "score":
        reading = read(args.assess or state / "readings.json")
        result = both_grades(report, reading, spec)
        if args.assess:
            repeat.continuation.seal(state / "readings.json", reading)
        records = [result]
    elif args.read == "finals":
        records = finals(archive, state)
    else:
        records = copies(archive, report, originals, terminal=args.read == "terminal")
    for row in records:
        print(canonical(row).decode())


if __name__ == "__main__":
    main()
