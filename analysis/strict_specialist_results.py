"""Inspect raw strict finals, then replay execution and construct A4/A3 copies."""
import argparse
import json
from pathlib import Path

from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts import research_q8_integrated as runner
from scripts import research_q8_strict as study
from scripts.research_q8_audit import audit_call, check_sequence, upstream
from scripts.research_q8_diagnostic_ledger import Budget, attempt, first_write, hazard, settlement


def raw_finals(worker):
    """Read the submitted model answers without parser or candidate output."""
    for path in sorted((worker / "panel").glob("session-*/*.response.json")):
        reply = read(path)
        yield {"call": path.name.removesuffix(".response.json"), "raw_id": reply["id"],
               "request_sha256": digest(read(path.with_name(
                   path.name.replace(".response.json", ".input.json")))["request"]),
               "final": reply["choices"][0]["message"].get("content") or ""}


def interrupted_writers(archive, worker, prepared, tokenizer):
    """Recover only the settled prefix; preserve and charge the rejected first attempt."""
    inventory, jobs, prior = prepared
    spec = runner.launch(archive, worker, inventory, live=False)
    out = worker / "panel"
    if read(out / "experiment.json") != spec or read(worker / "ended.json")["code"] == 0:
        raise ValueError("expected a failed original writer wave")
    folder, = out.glob("session-*/")
    finish = read(folder / "finished.json")
    info = runner.session_identity(folder)
    safety = [json.loads(line) for line in folder.with_suffix(".safety.jsonl").read_text().splitlines()]
    if (not finish["stopped"] or finish["completed"] or finish["pid"] != info["pid"]
            or not safety or any(row["hazard"] or hazard(row, safety[0]) for row in safety)):
        raise ValueError("unverified writer release or safety")
    paths = sorted(folder.glob("*.receipt.json"))
    prefix = inventory["order"][:len(paths)]
    budget = Budget(spec["pin"])
    checks = runner.segment(archive, folder, {**inventory, "order": prefix}, jobs,
                            tokenizer, budget, set(prior), [], live=None)
    model = runner.checked_model(archive, folder, inventory["config"])
    index = len(prefix)
    rejected = inventory["order"][index]
    expected = attempt(budget, folder, index, rejected, "primary", jobs[rejected][0])
    if (read(folder / f"{index+1:03}.attempt.json") != expected
            or len(list(folder.glob("*.attempt.json"))) != index + 1):
        raise ValueError("writer reservations differ from the known interrupted prefix")
    audit = audit_call(folder, rejected, jobs[rejected][0], model, tokenizer=tokenizer)
    verification = read(folder / f"{rejected}.verification.json")
    if audit["execution"] or audit["reasoning_state"] != "not-reported" or audit["contract"] != "pass":
        raise ValueError("writer interruption differs from the known missing reasoning telemetry")
    try:
        settlement(folder, expected, jobs[rejected][0], model, tokenizer, inventory["renders"][rejected],
                   prior | {item["raw_id"] for item in checks.values()})
    except ValueError as error:
        if str(error) != f"{rejected}: missing telemetry, invalid termination or cached prompt":
            raise
    else:
        raise ValueError("original failure did not reproduce")
    metrics = runner.measure(folder)
    check_sequence(metrics, {**checks, rejected: audit})
    log = runner.server_tasks(folder / "model.log", metrics["requests"], sha(folder / "model.log"))
    if log["issues"] or metrics["api_usd"] or audit["raw_id"] in prior | {item["raw_id"] for item in checks.values()}:
        raise ValueError("inconsistent writer session accounting")
    total_model_seconds = budget.model_seconds + verification["wall_seconds"]
    return {"settled": prefix, "rejected": rejected, "not_dispatched": inventory["order"][index+1:],
            "rejected_audit": audit, "model_seconds": total_model_seconds,
            "session_seconds": finish["end_epoch"] - info["start"],
            "prompt_tokens": budget.prompt_tokens + verification["usage"]["prompt_tokens"],
            "generated_tokens": budget.generated_tokens + verification["usage"]["completion_tokens"],
            "known_reasoning_tokens": budget.reasoning_tokens, "server_log": log}


def copies(archive, tokenizer, panel):
    primary, roles = study.prior_results(runner, archive, tokenizer, panel)
    writer_panel = panel + "-writers"
    writer_inputs = study.prepare(runner, archive, tokenizer, writer_panel)
    writer_inventory = writer_inputs[0]
    writer_run = study.worker_path(runner, archive, writer_panel)
    writer_results = {}
    writer_budget = None
    incomplete_writers = None
    if writer_inventory["order"] and (writer_run / "exit-code").exists():
        if (writer_run / "panel/complete.json").exists():
            runner.run(archive, writer_run, writer_inputs, tokenizer, live=False)
            writer_budget = read(writer_run / "panel/complete.json")["budget"]
            settled = writer_inventory["order"]
        else:
            incomplete_writers = interrupted_writers(archive, writer_run, writer_inputs, tokenizer)
            settled = incomplete_writers["settled"]
        for path in sorted((writer_run / "panel").glob("session-*/writer-*.decision.json")):
            label = path.name.removesuffix(".decision.json")
            if label not in settled:
                raise ValueError("unexpected decision for rejected writer")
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
            "incomplete_writers": incomplete_writers,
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
