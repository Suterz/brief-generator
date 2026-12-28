"""Inspect raw strict finals, then replay execution and construct A4/A3 copies."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read
from scripts import research_q8_integrated as runner
from scripts import research_q8_strict as study
from scripts.research_q8_audit import upstream
from scripts.research_q8_diagnostic_ledger import first_write


def raw_finals(worker):
    """Read the submitted model answers without parser or candidate output."""
    for path in sorted((worker / "panel").glob("session-*/*.response.json")):
        reply = read(path)
        yield {"call": path.name.removesuffix(".response.json"), "raw_id": reply["id"],
               "request_sha256": digest(read(path.with_name(
                   path.name.replace(".response.json", ".input.json")))["request"]),
               "final": reply["choices"][0]["message"].get("content") or ""}


def copies(archive, tokenizer, panel):
    primary, roles = study.prior_results(runner, archive, tokenizer, panel)
    writer_panel = panel + "-writers"
    writer_inputs = study.prepare(runner, archive, tokenizer, writer_panel)
    writer_inventory = writer_inputs[0]
    writer_run = study.worker_path(runner, archive, writer_panel)
    writer_results = {}
    writer_budget = None
    if writer_inventory["order"] and (writer_run / "panel/complete.json").exists():
        runner.run(archive, writer_run, writer_inputs, tokenizer, live=False)
        writer_budget = read(writer_run / "panel/complete.json")["budget"]
        for path in sorted((writer_run / "panel").glob("session-*/writer-*.decision.json")):
            label = path.name.removesuffix(".decision.json")
            key = writer_inventory["sources"][label]["writer_key"]
            writer_results[key] = read(path)
    root, manifest, _ = runner.baseline(archive)
    records = {}
    for index, (ref, revision) in enumerate(study.cases(runner, archive, root, manifest, panel), 1):
        label = f"case-{index:02}"
        user = study.user_message(revision, legacy=ref["block"] != "support")
        arms = {}
        for name, include in (("A4", True), ("A3", False)):
            result = study.combine(revision, user, roles[label], writer_results, include_evidence=include)
            if result.get("candidate"):
                content = result["candidate"]["packet"]
                for field in ("original_request", "retained_excerpts", "material_roles", "web_sources", "assignment"):
                    if content.get(field) != revision.packet.get(field):
                        raise ValueError(f"changed {field} in candidate")
            arms[name] = result
        records[label] = {"source": ref, "revision": revision.revision, "roles": roles[label], "arms": arms}
    return {"primary_sha256": digest(primary), "primary_budget": primary["budget"], "writer_budget": writer_budget,
            "writers_required": len(writer_inventory["order"]),
            "writers_omitted": writer_inventory["config"].get("omitted_writer_requests", []),
            "qualification_credit": 0, "cases": records}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("finals", "copies"))
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--tokenizer", type=Path, required=True)
    cli.add_argument("--panel", choices=study.PANELS, required=True)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.stage == "finals":
        for row in raw_finals(study.worker_path(runner, args.archive, args.panel)):
            print(json.dumps(row, ensure_ascii=False))
    elif args.out and not args.panel.endswith("-writers"):
        first_write(args.out, copies(args.archive, upstream(args.tokenizer), args.panel))
    else:
        cli.error("copies needs an output and a primary panel")


if __name__ == "__main__":
    main()
