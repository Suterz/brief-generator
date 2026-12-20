"""Offline controls for the direct role contract. No model calls or qualification credit."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read
from scripts import research_q8_direct as direct
from scripts.research_q8_audit import upstream
from scripts.research_q8_capture import body
from scripts.research_q8_comparison import POSTBOOT, write
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_protocol import DIRECT_STAGES, plan
from scripts.research_q8_qualification import direct_candidate
from scripts.research_q8_resolution import resolve
from scripts.research_q8_selection import comparison, station_tokenizer


def replay(archive, run, users, jobs):
    """Project B's existing fields only. Preserve the old false acceptance and insufficient proposal."""
    folder = archive / "reports-1214" / run
    study, grades = (read(folder / f"{name}.json") for name in ("study", "grades"))
    results = {}

    def no_call(*_):
        raise ValueError("a field replay cannot invoke a writer")

    for case, user in users.items():
        label = "B." + case.replace("/", ".") + ".applications"
        before, grade = study["reviews"][label], grades["reviews"][label]
        original = json.loads(before["final"])
        fields = {"basis": original["summary"], "findings": original["findings"], "unresolved": original["unresolved"]}
        text = json.dumps(fields, ensure_ascii=False)
        audit = before["audit"]
        status = {"status": audit["status"], "scorable": audit["execution"]}
        task = direct.parse(jobs[f"{case}.applications"], "applications", status, text)
        result = resolve(user, {"applications": task}, direct.ARM, no_call, write_single=False, screen=True)
        record = {"roles": ["applications"], "calls": {"applications": {"final": text}}, "result": result}
        if (not direct.faithful(record) or audit["response_sha256"] != grade["response_sha256"]
                or grade["judgment"] != result["disposition"] or grade["locations"] != list(result["targets"])
                or any(result["edits"][f["location"]]["replacement"] != f["replacement"] for f in fields["findings"])):
            raise ValueError(f"{run}/{label}: changed judgment or action")
        results[case] = {"response_sha256": audit["response_sha256"], "projection_sha256": digest(fields),
                         "previously_verified": before["task"]["verified"], "faithful": True,
                         "disposition": result["disposition"], "locations": list(result["targets"]),
                         "original_science": grade["science"], "original_draft": grade["repair"]}
    return results


def controls(archive, tokenizer, originals=None):
    baseline = read(archive / "reports-1214/comparison-1214-01.json")
    if comparison(archive, tokenizer, baseline["runs"]) != baseline:
        raise ValueError("archived comparison changed")
    selected = direct_candidate(baseline)
    report = {"candidate_sha256": digest(selected), "baseline_sha256": digest(baseline),
              "api_usd": 0, "new_calls": 0, "workloads": {}, "replays": {}}
    for stage in DIRECT_STAGES:
        cfg, users, _, jobs = plan(archive, stage, direct.ARM, originals=originals)
        renders = {key: offline_render(tokenizer, body(job["input"], schema=job["schema"], seed=cfg["seed"]))
                   for key, job in jobs.items()}
        report["workloads"][stage] = {
            "config": cfg, "calls": len(jobs), "renders": renders,
            "minimum_headroom": min(r["reserved_headroom"] for r in renders.values())}
        if stage == "applications":
            for run in ("archives", POSTBOOT, baseline["runs"]["ab"]):
                report["replays"][run] = replay(archive, run, users, jobs)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--originals", type=Path)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    tok = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(args.archive)
    report = controls(args.archive, tok, args.originals)
    if args.out:
        write(args.out, report)
    for stage, row in report["workloads"].items():
        print(stage, row["calls"], "primary calls; minimum headroom", row["minimum_headroom"])
    for name, rows in report["replays"].items():
        print(name, sum(r["previously_verified"] for r in rows.values()), "previously verified;",
              sum(r["faithful"] for r in rows.values()), "faithfully retained")
    print("Offline control digest", digest(report))


if __name__ == "__main__":
    main()
