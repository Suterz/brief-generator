"""Read raw Stage A submissions, then independently inspect applied and terminal copies."""
import argparse
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from scripts import research_q8_integrated as study
from scripts import research_q8_r4_continuation as continuation
from scripts import research_q8_r4_repeatability as repeat


def finals(archive, state):
    for path in sorted(state.glob("case-*-review-*.json")):
        reservation = read(path)
        directory = archive / reservation["worker"] / "panel" / path.stem
        capture = directory / f"{path.stem}.response.json"
        raw = read(capture) if capture.is_file() else {}
        yield {"review": path.stem, "reservation": reservation, "response": raw.get("id"),
               "final": raw["choices"][0]["message"].get("content") if raw else None}


def copies(archive, report, originals, *, terminal=False):
    for label, case in report["cases"].items():
        revision = originals[int(label.rsplit("-", 1)[1])]
        if not terminal:
            yield {"case": label, "original": True, "revision": revision.revision, "packet": revision.packet}
        for row in case["reviews"]:
            name = row["review"]
            if row["revision"] != revision.revision:
                raise ValueError("review applied to a different parent")
            if "candidate" in row:
                folder = archive / row["worker"] / "panel" / name
                decision = read(folder / f"{name}.decision.json")
                revision = continuation.next_revision(revision, decision)
                if revision.revision != row["candidate"] or digest(decision) != row["decision"]:
                    raise ValueError("different applied correction")
                if not terminal:
                    yield {"case": label, "review": name, "revision": revision.revision, "packet": revision.packet}
        if case["revision"] != revision.revision:
            raise ValueError("different terminal revision")
        if terminal:
            yield {"case": label, "revision": revision.revision, "packet": revision.packet}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("finals", "copies", "terminal", "score"))
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--panel", type=int, choices=range(1, 7), required=True)
    args = cli.parse_args()
    state = args.archive / repeat.CAMPAIGN / f"panel-{args.panel:02}"
    if args.mode == "finals":
        records = finals(args.archive, state)
    else:
        if not args.tokenizer:
            cli.error("requires the verified local tokenizer")
        tokenizer = study.upstream(args.tokenizer)
        spec, originals, ids = repeat.preflight(args.archive, tokenizer)
        report = repeat.run(args.archive, spec, originals, ids, tokenizer, args.panel)
        if args.mode == "score":
            reading = read(state / "assessment.json")
            result = repeat.grade(report, reading)
            issues = [item for case in reading["cases"].values() for item in case["obligations"].values()]
            records = [{**result, "budget": report["budget"], "obligations": len(issues),
                        "defect_metrics": {field: sum(row[field] for row in issues) for field in
                                           ("recognized", "localized", "proposed", "applied", "resolved")},
                        "repairs": sum(case["repairs"] for case in report["cases"].values()),
                        "sound": sum(case["sound"] for case in reading["cases"].values())}]
        else:
            records = copies(args.archive, report, originals, terminal=args.mode == "terminal")
    for row in records:
        print(canonical(row).decode())


if __name__ == "__main__":
    main()
