"""Run one fresh local research stage, or replay its frozen inputs and independently grade the receipts."""
import argparse
import os
from pathlib import Path
import time

from briefgen.contracts import canonical, digest, read, save
from briefgen.runtime import process_identity, sha
from scripts import research_q8_direct as direct
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_q8_audit import check_sequence, read_session, upstream
from scripts.research_q8_comparison import write
from scripts.research_q8_crossover import session
from scripts.research_q8_installation import check_mapping
from scripts.research_q8_metrics import measure, optional, summarize
from scripts.research_q8_protocol import DIRECT_STAGES, STAGES, Transactions, implementation, plan, workflow
from scripts.research_q8_scoring import evaluate, unused_drafts
from scripts.research_q8_selection import comparison, fresh, metadata, session_identity, station_tokenizer, verify_selection
from scripts.research_q8_telemetry import server_tasks


# Verified edition through the 3/4 materiality, 4/4 adjacent and 2/4 original-order trials.
ORDER_EVIDENCE = "92b2845323e049f1b15188d62119e31c652995028eac21d39c37ca0f24847a7b"


def checked_name(run):
    if Path(run).name != run or not run.startswith("q8-1214-"):
        raise ValueError("expected one named research run")
    return run


def direct_candidate(baseline):
    """New prospective qualification. No A/B/C eligibility or correction credit carries over."""
    if digest(baseline) != "ca6dc1fe44f374bd7a92eaa6b3a90513e41acead574971488ec80f8e98f3e812":
        raise ValueError("expected the original comparison through dd87c41")
    return {"arm": direct.ARM, "comparison": baseline, "implementation": implementation(),
            "rubric": sha(direct.RUBRIC), "write_single": False}


def ordered_candidate(archive, baseline):
    """Freeze the selected order. Earlier direct sessions exclude reuse and earn no stage credit."""
    candidate = direct_candidate(baseline)
    reports = archive / "reports-1214"
    evidence = read(reports / "edition-12/execution.json")
    if digest(evidence) != ORDER_EVIDENCE:
        raise ValueError("expected the graded ordering experiment and unchanged control")
    sessions, ids = [], set()
    first = evidence["order"].index("q8-1214-direct-applications-e70a4a0")
    for name in evidence["order"][first:]:
        directory = reports / name
        study, grades, scores = (read(directory / f"{key}.json") for key in ("study", "grades", "scores"))
        if (digest(scores) != evidence["runs"][name]["scores_sha256"]
                or digest(study) != scores["study_sha256"] or digest(grades) != scores["grading_sha256"]):
            raise ValueError(f"{name}: earlier direct evidence changed")
        calls = [call for row in study["records"].values() for call in row["calls"].values()]
        ids.update(fresh(sessions, ids, study["session"], calls))
        sessions.append(study["session"])
    return {**candidate, "presentation": "adjacent", "evidence_sha256": ORDER_EVIDENCE,
            "excluded_sessions": sessions, "excluded_ids": sorted(ids)}


def first_ordered_attempt(archive, worker, stage, previous):
    prefix = "q8-1214-ordered-"
    if (not worker.name.startswith(prefix + stage + "-") or worker.name in previous
            or {p.name for p in archive.glob(prefix + "*")} != {*previous, worker.name}):
        raise ValueError("retain every ordered qualification attempt; no retries or omitted runs")


def workload(archive, selection, stage, earlier, *, originals=None):
    stages = list(DIRECT_STAGES if selection.get("arm") == direct.ARM else STAGES)
    if stage not in stages or [item["stage"] for item in earlier] != stages[:stages.index(stage)]:
        raise ValueError("incomplete or out-of-order qualification history")
    config, users, key, jobs = plan(archive, stage, selection["arm"], originals=originals,
                                    presentation=selection.get("presentation"))
    if config["implementation"] != selection["implementation"]:
        raise ValueError("reviewer implementation changed: need new selection and earlier regression runs")
    config.update(selection_sha256=digest(selection), write_single=selection["write_single"], earlier=earlier)
    return config, users, key, jobs


def execute(root, out, selection, batch):
    config, users, key, jobs = batch
    directory = metadata(root / "reviewer-v8", selection["comparison"]["runs"]["install"])
    with session(root, out, MODEL) as call:
        read_session(out, MODEL)
        check_mapping(out, directory)
        identity = process_identity(call.runtime_pid)
        if not identity:
            raise ValueError("server process is unavailable")
        save(out / "study.json", config)
        save(out / "selection.json", selection)
        transactions = Transactions(out, config["seed"], temperature=config.get("temperature", 1.0), call=call)
        results = workflow(config, users, key, jobs, transactions, originals=root)
        if process_identity(call.runtime_pid) != identity:
            raise ValueError("server process changed")
        save(out / "results.json", results)
    save(out / "finished.json", {"end_epoch": time.time(), "pid": call.runtime_pid, "process": identity,
                                "grading": "pending",
                                "calls": transactions.calls, "order": list(transactions.calls),
                                "seals": transactions.seals, "results_sha256": sha(out / "results.json")})


def science_order(seals, requests):
    for prefix, seal in seals.items():
        for label, row in requests.items():
            if label.startswith("citation-") != bool(prefix):
                continue
            if row["stage"] == "science":
                if row["ended"] is not None and row["ended"] > seal["ready"]:
                    raise ValueError("science seal preceded the final review")
            elif row["started"] is not None and row["started"] < seal["accepted"]:
                raise ValueError("extraction or follow-up preceded independent inventory submission")


def records(folder, users, config, results, transactions, metrics):
    """A record binds raw answers without hidden reasoning to the exact packet, costs and retained actions."""
    output, used = {}, set()
    inventories = {prefix: read(folder / f"{prefix}science-grades.json")["reviews"]
                   for prefix in transactions.seals}
    for case, user in users.items():
        result = dict(results[case])
        rerun = result.pop("rereview", None)
        rounds = [("", user, result)]
        if rerun is not None:
            rounds.append(("citation-", result["citation_copy"], rerun))
        for prefix, original, outcome in rounds:
            base = prefix + case.replace("/", ".") + "."
            roles = config["roles"][case]
            calls, costs = {}, []
            for label, check in transactions.calls.items():
                if not label.startswith(base):
                    continue
                raw = optional(folder / f"{label}.response.json")
                text = raw["choices"][0]["message"].get("content") if raw else None
                calls[label.removeprefix(base)] = {**check, "final": text}
                costs.append(metrics["requests"][label])
                if label in used:
                    raise ValueError("ambiguous case label")
                used.add(label)
            if not set(roles) <= calls.keys():
                raise ValueError("primary roles missing from case record")
            record = {"case": case, "user_sha256": digest(original), "roles": roles,
                      "result": outcome, "calls": calls, "costs": summarize(costs)}
            if config.get("presentation") == "adjacent":
                record["presented_sha256"] = digest(direct.adjacent(original))
            if config["arm"] == "C":
                record["inventory"] = {role: inventories[prefix][base + role] for role in roles}
            record["unused_drafts"] = unused_drafts(record)
            output[prefix + case] = record
    if used != transactions.calls.keys():
        raise ValueError("unassigned model call")
    return output


def repeat_comparison(config, rows, selection, studies):
    """Find repeated inputs by packet identity, including the relabeled historical cases."""
    stage = config["stage"]
    if stage == "first" and config["arm"] != direct.ARM:
        run = selection["comparison"]["runs"]["applications" if config["arm"] == "C" else "ab"]
        earlier = {case: {"applications": audit} for case, audit in
                   selection["comparison"]["applications"][config["arm"]].items()}
        sources = {case: case for case in earlier}
    elif stage in {"first", "repeat", "twenty", "historical", "core"}:
        prior = studies[{"first": "applications", "historical": "twenty", "core": "historical"}.get(stage, "first")]
        run, previous = prior["run"], prior["records"]
        originals = {row["user_sha256"]: case for case, row in previous.items() if not case.startswith("citation-")}
        sources = {case: originals[row["user_sha256"]] for case, row in rows.items()
                   if not case.startswith("citation-") and row["user_sha256"] in originals}
        earlier = {case: {role: previous[label]["calls"][role] for role in previous[label]["roles"]}
                   for case, label in sources.items()}
    else:
        return {}
    same_seed = stage in {"first", "twenty", "historical"}
    comparison = {}
    for case, roles in earlier.items():
        for role, before in roles.items():
            after = rows[case]["calls"][role]
            if before.get("raw_id") and before["raw_id"] == after.get("raw_id"):
                raise ValueError("reused model completion")
            equal_request = before["request_sha256"] == after["request_sha256"]
            if same_seed != equal_request:
                raise ValueError("unexpected change to the repeated request or seed")
            # A failed preflight retains an attempt and is separately ineligible for a clean result.
            if after["status"] != "preflight_failure" and any(
                    before[key] != after[key] for key in
                    ("model_sha256", "rendered_sha256", "token_ids_sha256", "upstream_ids_sha256")):
                raise ValueError("prompt, tokenization or model changed in the repeat")
            comparison[f"{case}.{role}"] = {
                "prior_run": run, "prior_case": sources[case], "case": case, "role": role,
                "same_request": equal_request, "execution": after["execution"],
                "same_final": before["final_sha256"] == after["final_sha256"] if after["final_sha256"] else None,
                "same_reasoning": (before["reasoning_sha256"] == after["reasoning_sha256"]
                                   if after.get("reasoning_sha256") else None),
                "responses": [before["response_sha256"], after["response_sha256"]],
            }
    if len(comparison) != {"first": 4, "repeat": 16, "twenty": 16, "historical": 14, "core": 34}[stage]:
        raise ValueError("missing matched repeats")
    return comparison


def inspect(archive, run, selection, batch, tokenizer, studies):
    config, users, _, jobs = batch
    worker = archive / checked_name(run)
    folder = worker / "panel"
    if (worker / "exit-code").read_text().strip() != "0":
        raise ValueError("worker did not finish; retain first attempt and inspect failure")
    if read(folder / "study.json") != config or read(folder / "selection.json") != selection:
        raise ValueError("unmatched study or candidate selection")
    model = read_session(folder, MODEL)
    directory = metadata(archive, selection["comparison"]["runs"]["install"])
    mapping = check_mapping(folder, directory)
    finish = read(folder / "finished.json")
    transactions = Transactions(folder, config["seed"], temperature=config.get("temperature", 1.0),
                                model=model, tokenizer=tokenizer)
    replay = workflow(config, users, batch[2], jobs, transactions)
    if (canonical(replay) != canonical(read(folder / "results.json"))
            or finish["results_sha256"] != sha(folder / "results.json") or finish["seals"] != transactions.seals
            or finish["order"] != list(transactions.calls)
            or finish["calls"] != {k: v["request_sha256"] for k, v in transactions.calls.items()}):
        raise ValueError("replay differs from the captured decisions, inventory or requests")
    metrics = measure(folder)
    check_sequence(metrics, transactions.calls)
    if config["arm"] == direct.ARM:
        metrics["server_tasks"] = server_tasks(folder / "model.log", metrics["requests"],
                                                metrics["session_sha256"]["model.log"])
    science_order(transactions.seals, metrics["requests"])
    current = session_identity(folder)
    launch, start, end = (read(worker / f"{f}.json") for f in ("launch", "started", "ended"))
    times = [m for m in metrics["requests"].values() if m["started"] is not None]
    if (launch["revision"] != metrics["revision"] or launch["cmd"] != start["cmd"] or end["code"] != 0
            or "scripts.research_q8_qualification" not in start["cmd"]
            or start["cmd"][start["cmd"].index("--stage") + 1] != config["stage"]
            or launch["identity"][0] != current["boot"] or int((worker / "worker.pid").read_text()) != launch["pid"]
            or finish["process"][0] != current["boot"] or finish["pid"] != current["pid"]
            or not start["epoch"] <= current["start"] < current["end"] <= end["epoch"]
            or any(m["started"] < current["start"] or m["ended"] > current["end"] for m in times)):
        raise ValueError("detached worker, runtime and generation identities or intervals differ")
    previous = selection["comparison"]
    sessions = [*previous["sessions"], *selection.get("excluded_sessions", ()),
                *(s["session"] for s in studies.values())]
    identifiers = set(previous["raw_ids"]).union(selection.get("excluded_ids", ()))
    for study in studies.values():
        identifiers.update(study["raw_ids"])
    ids = fresh(sessions, identifiers, current, transactions.calls.values())
    if current["model_sha256"] != sessions[-1]["model_sha256"]:
        raise ValueError("different serving profile in the scored run")
    rows = records(folder, users, config, replay, transactions, metrics)
    comparisons = repeat_comparison(config, rows, selection, studies)
    return {"run": run, "config": config, "session": current, "raw_ids": sorted(ids), "mapping": mapping,
            "order": finish["order"], "seals": finish["seals"], "records": rows, "measurements": metrics,
            "repeats": comparisons, "worker": {k: sha(worker / k) for k in
                                              ("launch.json", "started.json", "ended.json", "worker.pid",
                                               "run.log", "exit-code")}}


def score(study, users, key, grades):
    result = evaluate(study, users, key, grades)
    metrics = study["measurements"]
    memory, totals = metrics["server_memory"], metrics["summary"]
    accounting = (metrics["api_usd"] == 0 and metrics["load_seconds"] and metrics["elapsed_seconds_including_waits"]
                  and all(memory[k] is not None for k in
                          ("peak_vram_mib", "peak_rss_gib", "peak_process_swap_gib", "peak_host_swap_gib"))
                  and totals["timed_calls"] == totals["calls"] == totals["execution_verified"] == totals["attempts"])
    if study["config"].get("arm") == direct.ARM:
        accounting = accounting and not metrics["server_tasks"]["issues"]
        if "presentation" in study["config"]:
            accounting = accounting and all(call.get("completion_counts", {}).get("difference") == 0
                                            for row in study["records"].values() for call in row["calls"].values())
    result.update(accounting=bool(accounting), clean=result["clean"] and bool(accounting))
    return result


def previous_stages(archive, selection, tokenizer, previous):
    """Recheck every earlier run, independent reading and score. A receipt with a pass flag alone is insufficient."""
    if selection.get("arm") == direct.ARM:
        stages = DIRECT_STAGES
        baseline = comparison(archive, tokenizer, selection["comparison"]["runs"])
        expected = ordered_candidate(archive, baseline) if "presentation" in selection else direct_candidate(baseline)
        if selection != expected:
            raise ValueError("direct reviewer, writer policy or grading protocol changed")
    else:
        stages = STAGES
        verify_selection(archive, tokenizer, selection)
    if len(previous) > len(stages) or len(set(previous)) != len(previous):
        raise ValueError("unknown or repeated qualification stage")
    earlier, studies = [], {}
    for stage, name in zip(stages, previous):
        batch = workload(archive, selection, stage, list(earlier))
        study = inspect(archive, name, selection, batch, tokenizer, studies)
        folder = archive / "reports-1214" / name
        if canonical(study) != canonical(read(folder / "study.json")):
            raise ValueError(f"{name}: changed raw evidence")
        reviewed = score(study, batch[1], batch[2], read(folder / "grades.json"))
        if canonical(reviewed) != canonical(read(folder / "scores.json")) or not reviewed["clean"]:
            raise ValueError(f"{name}: previous independent stage was not clean or the score changed")
        earlier.append({"stage": stage, "run": name, "scores_sha256": digest(reviewed)})
        studies[stage] = study
    return earlier, studies


def audit(archive, run, tokenizer, *, grading=False):
    folder = archive / checked_name(run) / "panel"
    config, selection = (read(folder / f"{f}.json") for f in ("study", "selection"))
    earlier, studies = previous_stages(archive, selection, tokenizer, [r["run"] for r in config["earlier"]])
    batch = workload(archive, selection, config["stage"], earlier)
    study = inspect(archive, run, selection, batch, tokenizer, studies)
    report = archive / "reports-1214" / run
    if grading:
        if canonical(study) != canonical(read(report / "study.json")):
            raise ValueError("evidence changed after inspection")
        result = score(study, batch[1], batch[2], read(report / "grades.json"))
        write(report / "scores.json", result)
        print("Independent result", result["summary"], "clean", result["clean"])
    else:
        report.mkdir(parents=True, exist_ok=False)
        write(report / "study.json", study)
        print("For independent reading", digest(study))
        for label, record in study["records"].items():
            print(label, digest(record), record["result"]["disposition"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    location = cli.add_mutually_exclusive_group(required=True)
    location.add_argument("--root", type=Path, help="execute on the workstation")
    location.add_argument("--archive", type=Path, help="read completed runs without inference")
    cli.add_argument("--stage", choices=tuple(DIRECT_STAGES))
    candidate = cli.add_mutually_exclusive_group()
    candidate.add_argument("--selection", type=Path)
    candidate.add_argument("--direct", action="store_true", help="start or continue the prospective direct protocol")
    candidate.add_argument("--ordered", action="store_true", help="qualify the selected scenario-before-result order")
    cli.add_argument("--previous", nargs="*", default=[], help="all previously passed run names, in order")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--run")
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--grade", action="store_true")
    args = cli.parse_args()
    os.umask(0o077)
    if args.root:
        if (not args.stage or not (args.selection or args.direct or args.ordered)
                or not args.out or args.run or args.grade or args.tokenizer):
            cli.error("execution requires --stage, a candidate, and a fresh --out")
        archive = args.root / "reviewer-v8"
        if (args.out.exists() or args.out.name != "panel" or args.out.parent.parent.resolve() != archive.resolve()
                or checked_name(args.out.parent.name) in args.previous):
            cli.error("use a fresh qualification worker directory")
        if args.selection:
            selection = read(args.selection)
        else:
            baseline = read(archive / "reports-1214/comparison-1214-01.json")
            selection = ordered_candidate(archive, baseline) if args.ordered else direct_candidate(baseline)
        if "presentation" in selection:
            first_ordered_attempt(archive, args.out.parent, args.stage, args.previous)
        prior, _ = previous_stages(archive, selection, station_tokenizer(archive), args.previous)
        batch = workload(archive, selection, args.stage, prior, originals=args.root)
        execute(args.root, args.out, selection, batch)
    elif not args.run or args.out or args.stage or args.selection or args.direct or args.ordered or args.previous:
        cli.error("offline replay requires --archive and --run")
    else:
        tokenizer = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(args.archive)
        audit(args.archive, args.run, tokenizer, grading=args.grade)


if __name__ == "__main__":
    main()
