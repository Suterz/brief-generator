"""Audit the educational diagnostic without treating structural validity as science."""
import argparse
import json
from pathlib import Path
import subprocess

from analysis.integrated_assessment import exact_copy
from briefgen.contracts import digest, read
from scripts import research_q8_educational as study
from scripts import research_q8_integrated as runner
from scripts.research_q8_audit import upstream
from scripts.research_q8_diagnostic_ledger import first_write


def worker_path(archive, panel):
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=runner.REPO, text=True).strip()
    return archive / f"q8-1214-integrated-{panel}-{revision[:7]}"


def raw(profile, worker, archive, archival):
    folders = {path.stem.split(".")[0]: path.parent
               for path in (worker / "panel").glob("session-*/review-*.response.json")}
    if profile == "educational-r0":
        folders.update({label: archive / ref["run"] / "panel/session-01" for label, ref in archival.items()})
    for label, folder in sorted(folders.items()):
        reply = read(folder / f"{label}.response.json")
        request = read(folder / f"{label}.input.json")["request"]
        yield label, folder, {"raw_id": reply["id"], "request_sha256": digest(request),
                              "final": reply["choices"][0]["message"].get("content") or ""}


def mechanical_copy(revision, decision, text, minimal):
    try:
        answer = json.loads(text)
        items = answer["edits" if minimal else "findings"]
        if not isinstance(items, list) or items != [row["submitted"] for row in decision["items"]]:
            return False
        if answer["unresolved"] != decision.get("unresolved"):
            return False
    except (TypeError, KeyError, ValueError):
        return False
    candidate = decision.get("candidate")
    if not candidate:
        return decision["decision"] in {"accept", "withhold"}
    if candidate["packet"].get("web_sources") != revision.packet.get("web_sources"):
        return False
    return exact_copy(revision, decision, {"expected": "material_correction"})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("finals", "copies"))
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--tokenizer", type=Path, required=True)
    cli.add_argument("--panel", choices=study.PANELS, required=True)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    tokenizer = upstream(args.tokenizer)
    prepared = runner.prepare(args.archive, tokenizer, args.panel)
    inventory, _, _ = prepared
    worker = worker_path(args.archive, args.panel)
    raws = list(raw(args.panel, worker, args.archive, inventory["archival"]))
    if args.stage == "finals":
        for label, _, row in raws:
            print(json.dumps({"case": label, **row}, ensure_ascii=False))
        return
    if not args.out:
        cli.error("copies requires a new output")
    runner.run(args.archive, worker, prepared, tokenizer, live=False)
    report = {"workload": read(worker / "panel/complete.json")["budget"], "archival": inventory["archival"],
              "qualification_credit": 0, "cases": {}}
    root, manifest, _ = runner.baseline(args.archive)
    originals = dict(zip((f"review-{i:03}" for i in range(1, 13)),
                        study.panel_cases(runner, args.archive, root, manifest), strict=True))
    for label, folder, row in raws:
        ref, revision = originals[label]
        decision = read(folder / f"{label}.decision.json")
        if decision["revision"] != revision.revision or decision["final_sha256"] != digest(row["final"]):
            raise ValueError("wrong review decision or raw response")
        report["cases"][label] = {"source": ref, "raw_id": row["raw_id"], "decision": decision,
                                  "mechanical_copy": mechanical_copy(revision, decision, row["final"],
                                                                     inventory["config"]["minimal"])}
    first_write(args.out, report)


if __name__ == "__main__":
    main()
