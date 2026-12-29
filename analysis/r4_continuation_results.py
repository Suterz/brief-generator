"""Read raw Stage 1–2 R4 submissions, inspect copies, and combine replayed trajectories."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from briefgen.contracts import canonical, digest, read
from scripts import research_q8_r4_continuation as continuation
from scripts.research_q8_audit import upstream


def stages(archive, folder_names):
    for name in folder_names:
        if Path(name).name != name or not name.startswith("q8-1214-r4-"):
            raise ValueError("expected a bounded R4 worker name")
        worker = archive / name
        cmd = read(worker / "launch.json")["cmd"]
        stage = cmd[cmd.index("--stage") + 1]
        if stage not in continuation.STAGES:
            raise ValueError("unknown continuation stage")
        yield worker, stage


def raw(archive, worker, stage):
    """Read submissions before looking at a parsed decision or candidate."""
    state = archive / continuation.CAMPAIGN / stage
    for reservation in sorted(state.glob("case-*-review-*.json")):
        owner = read(reservation)["worker"]
        if Path(owner).name != owner or not owner.startswith("q8-1214-r4-"):
            raise ValueError("invalid session owner")
        name = reservation.stem
        directory = archive / owner / "panel" / name
        path = directory / f"{name}.response.json"
        row = {"stage": stage, "worker": worker.name, "review": name, "reservation": read(reservation)}
        if path.is_file():
            response = read(path)
            row.update(response=response["id"], final=response["choices"][0]["message"].get("content"))
        else:
            row.update(response=None, final=None)
        yield row


def combine(inventory, reports):
    """Report operational disposition; the independent reading supplies educational grades."""
    reviewed = {}
    usages = []
    for report in reports:
        for case, result in report["cases"].items():
            if case in reviewed or inventory["cases"][case]["archive_disposition"] != "material_correction":
                raise ValueError("unexpected continued case")
            reviewed[case] = result
            usages.extend(result["reviews"])
    cases = {}
    for case, initial in inventory["cases"].items():
        if case in reviewed:
            final = reviewed[case]
            cases[case] = {"initial": initial, **final}
        elif initial["archive_disposition"] == "accept":
            cases[case] = {"initial": initial, "status": "accept", "revision": initial["archive_revision"],
                           "repairs": 0, "reviews": []}
        else:
            cases[case] = {"initial": initial, "status": "undispatched", "revision": initial["candidate"],
                           "repairs": 1, "reviews": []}
    budget = {key: sum(row["budget"][key] for row in usages) for key in (
        "input", "generated", "known_reasoning", "model_seconds", "serving_seconds", "api_usd")}
    budget["new_reviews"] = len(usages)
    return {"cases": cases, "budget": budget, "stage_reports": [digest(report) for report in reports],
            "release": False, "qualification_credit": 0}


def copies(archive, report, original_cases):
    for label, result in report["cases"].items():
        position = int(label.rpartition("-")[-1])
        revision = original_cases[position][1]
        yield {"case": label, "revision": revision.revision, "packet": revision.packet, "archived_candidate": True}
        for row in result["reviews"]:
            name = row["review"]
            decision = read(archive / row["worker"] / "panel" / name / f"{name}.decision.json")
            revised = continuation.next_revision(revision, decision)
            if row.get("candidate"):
                if revised.revision != row["candidate"]:
                    raise ValueError("review and applied revision disagree")
                revision = revised
                yield {"case": label, "revision": revision.revision, "packet": revision.packet, "review": name}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("finals", "audit", "copies"))
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("workers", nargs="+")
    args = cli.parse_args()
    selected = list(stages(args.archive, args.workers))
    if args.mode == "finals":
        for worker, stage in selected:
            for row in raw(args.archive, worker, stage):
                print(canonical(row).decode())
        return
    if not args.tokenizer or len({stage for _, stage in selected}) != len(selected):
        cli.error("audit requires the pinned tokenizer and distinct stages")
    tokenizer = upstream(args.tokenizer)
    with TemporaryDirectory(prefix="r4-report-") as text:
        inventory, cases, prior = continuation.prepare(args.archive, tokenizer, Path(text))
    reports = []
    for worker, stage in selected:
        gate = read(worker / "panel/complete.json")["gate"]
        reports.append(continuation.run(args.archive, worker, stage, digest(inventory), cases, prior, tokenizer,
                                        live=False, gate=gate))
    if args.mode == "copies":
        for report in reports:
            for row in copies(args.archive, report, cases):
                print(canonical(row).decode())
        return
    print(canonical(combine(inventory, reports)).decode())


if __name__ == "__main__":
    main()
