"""A single-variable replay of selected primary calls. No writer, retries or qualification credit."""
import argparse
import os
from pathlib import Path
import time

from briefgen.contracts import canonical, digest, read, save
from briefgen.runtime import process_identity, sha
from scripts import research_q8_direct as direct
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_q8_audit import audit_call, check_sequence, read_session, upstream
from scripts.research_q8_capture import body, capture, expected_text
from scripts.research_q8_comparison import SCIENCE, grounded, write
from scripts.research_q8_crossover import session
from scripts.research_q8_inputs import cohort
from scripts.research_q8_installation import check_mapping
from scripts.research_q8_metrics import measure, optional
from scripts.research_q8_protocol import plan
from scripts.research_q8_qualification import checked_name
from scripts.research_q8_scoring import assess_unused, required
from scripts.research_q8_selection import fresh, metadata, session_identity, station_tokenizer
from scripts.research_q8_telemetry import server_tasks
from scripts.research_task_architecture import joined


REFERENCE = "q8-1214-direct-repeat-9448321"
CONFIG = "c4761355bd4ac7bdaa38c419f4ce9a4af36950dc3cfee993266f5d820d4253e2"
ROLES = {"fresh/dev-07": "recorded_facts", "fresh/dev-03": "recorded_facts", "history/brief-07": "applications"}
EFFORT_RUN = "q8-1214-effort-c8888ca"
EFFORT_PLAN = "15eddcf6062e76cc308516c2d3cf379d94c72994370bfbd9b3187f9a644c66f5"


def matched(job, before, tokenizer, *, change):
    """Compare either intervention directly with the seed-1437, effort-50 control."""
    options = {"schema": job["schema"], "seed": 1437}
    original = body(job["input"], **options)
    if before["rendered_reasoning_effort"] != 50 or before["prompt"] != expected_text(original, False):
        raise ValueError("unmatched original prompt")
    if change == "effort":
        request = body(job["input"], **options, effort=75)
        wanted = {**original, "reasoning_effort": "high"}
        prompt = before["prompt"].replace("Reasoning Effort: 50", "Reasoning Effort: 75", 1)
        ids = before["token_ids"]
        if ids[8:9] != [1328]:
            raise ValueError("unmatched native effort control")
        tokens, effort = ids[:8] + [2402] + ids[9:], 75
    elif change == "temperature":
        request = body(job["input"], **options, temperature=0.7)
        wanted = {**original, "temperature": 0.7}
        prompt, tokens, effort = before["prompt"], before["token_ids"], 50
    else:
        raise ValueError("expected one controlled intervention")
    text = expected_text(request, False)
    ids = tokenizer.encode(text, add_special_tokens=False).ids
    if request != wanted or text != prompt or ids != tokens:
        raise ValueError(f"unmatched {change} control")
    return request, {"token_ids": ids, "rendered_reasoning_effort": effort}


def effort_result(archive, reference_scores):
    """Require the recorded first intervention to have failed on the original shadow objection."""
    folder = archive / "reports-1214" / EFFORT_RUN
    study, grades, scores = (read(folder / f"{name}.json") for name in ("study", "grades", "scores"))
    if (study["run"] != EFFORT_RUN or digest(study["diagnostic"]) != EFFORT_PLAN
            or study["diagnostic"]["reference_scores_sha256"] != digest(reference_scores)
            or score(study, grades, *cohort(archive, "four")) != scores or not scores["accounting"]
            or not grades["reviews"]["fresh/dev-07"]["unnecessary"]
            or "example/limits[0]" not in scores["outcomes"]["fresh/dev-07"]["locations"]):
        raise ValueError("need the independently graded effort failure against the same control")
    return digest(scores)


def prepare(archive, tokenizer):
    cfg, _, _, jobs = plan(archive, "repeat", direct.ARM)
    panel = archive / REFERENCE / "panel"
    folder = archive / "reports-1214" / REFERENCE
    old = read(folder / "study.json")
    scores, grades = (read(folder / f"{n}.json") for n in ("scores", "grades"))
    if (old["run"] != REFERENCE or digest(old["config"]) != CONFIG or digest(old) != scores["study_sha256"]
            or digest(grades) != scores["grading_sha256"] or scores["clean"] or not scores["accounting"]
            or grades["reviews"]["fresh/dev-07"]["roles"]["recorded_facts"]["science"] != "incorrect"
            or any(old["config"][k] != v for k, v in cfg.items() if k != "implementation")):
        raise ValueError("need the independently graded failure under the original settings")
    model = read_session(panel, MODEL)
    controls, pins = {}, {}
    for case, role in ROLES.items():
        key = case + "." + role
        label, job = key.replace("/", "."), jobs[key]
        original = body(job["input"], schema=job["schema"], seed=cfg["seed"])
        prior = audit_call(panel, label, original, model, tokenizer=tokenizer)
        if (not prior["execution"] or prior["contract"] != "pass"
                or any(old["records"][case]["calls"][role][k] != v for k, v in prior.items())):
            raise ValueError(f"{label}: unmatched original call")
        request, expected = matched(job, read(panel / f"{label}.preflight.json"), tokenizer, change="temperature")
        controls[label] = (job, request, expected)
        pins[label] = {"before": prior["response_sha256"], "request": digest(request),
                       "tokens": digest(expected["token_ids"])}
    settings = {"reference": REFERENCE, "reference_scores_sha256": digest(scores), "arm": cfg["arm"],
                "prior_intervention": EFFORT_RUN, "prior_scores_sha256": effort_result(archive, scores),
                "implementation": cfg["implementation"], "rubric": cfg["rubric"], "order": list(controls),
                "seed": cfg["seed"], "effort": 50, "temperature": 0.7, "retries": 0, "pins": pins}
    return settings, controls, old


def tasks(folder, controls, *, call=None, model=None, tokenizer=None):
    results, audits = {}, {}
    for label, (job, request, expected) in controls.items():
        role = label.rsplit(".", 1)[1]
        if call is not None:
            status = capture(call, label, job["input"], schema=job["schema"], seed=request["seed"],
                             effort=expected["rendered_reasoning_effort"], temperature=request["temperature"],
                             expected=expected)
        else:
            audits[label] = audit_call(folder, label, request, model, tokenizer=tokenizer, expected=expected)
            status = read(folder / f"{label}.verification.json")
        raw = optional(folder / f"{label}.response.json")
        text = raw["choices"][0]["message"].get("content") if raw else ""
        results[label] = direct.parse(job, role, status, text)
        if call is None:
            audits[label]["final"] = text
    return results, audits


def execute(root, out, settings, controls, directory):
    with session(root, out, MODEL) as call:
        read_session(out, MODEL)
        check_mapping(out, directory)
        identity = process_identity(call.runtime_pid)
        save(out / "study.json", settings)
        results, _ = tasks(out, controls, call=call)
        if not identity or process_identity(call.runtime_pid) != identity:
            raise ValueError("server changed during the diagnostic")
        save(out / "results.json", results)
    save(out / "finished.json", {"end_epoch": time.time(), "pid": call.runtime_pid, "process": identity,
                                 "order": list(results), "results_sha256": sha(out / "results.json")})


def inspect(worker, settings, controls, old, directory, tokenizer):
    folder = worker / "panel"
    if (worker / "exit-code").read_text().strip() != "0" or read(folder / "study.json") != settings:
        raise ValueError("incomplete or changed targeted run")
    model = read_session(folder, MODEL)
    mapping = check_mapping(folder, directory)
    actual, audits = tasks(folder, controls, model=model, tokenizer=tokenizer)
    end = read(folder / "finished.json")
    if (end["order"] != list(actual) or end["results_sha256"] != sha(folder / "results.json")
            or canonical(actual) != canonical(read(folder / "results.json"))):
        raise ValueError("targeted task recording changed")
    metrics = measure(folder)
    check_sequence(metrics, audits)
    metrics["server_tasks"] = server_tasks(folder / "model.log", metrics["requests"],
                                            metrics["session_sha256"]["model.log"])
    current = session_identity(folder)
    sessions, ids = [old["session"]], set(old["raw_ids"])
    if settings.get("prior_intervention") == EFFORT_RUN:
        previous = read(worker.parent / "reports-1214" / EFFORT_RUN / "study.json")
        sessions.append(previous["session"])
        ids.update(c["raw_id"] for rec in previous["records"].values() for c in rec["calls"].values())
    fresh(sessions, ids, current, audits.values())
    launch, start, stop = (read(worker / f"{f}.json") for f in ("launch", "started", "ended"))
    timed = [r for r in metrics["requests"].values() if r["started"] is not None]
    if (current["model_sha256"] != old["session"]["model_sha256"] or launch["revision"] != metrics["revision"]
            or start["cmd"] != launch["cmd"] or "scripts.research_q8_targeted" not in start["cmd"]
            or launch["pid"] != int((worker / "worker.pid").read_text()) or stop["code"] != 0
            or end["pid"] != current["pid"] or end["process"][0] != current["boot"]
            or launch["identity"][0] != current["boot"]
            or not start["epoch"] <= current["start"] < current["end"] <= stop["epoch"]
            or any(r["started"] < current["start"] or r["ended"] > current["end"] for r in timed)):
        raise ValueError("targeted worker or server identity changed")
    records = {}
    for case, role in ROLES.items():
        label = case.replace("/", ".") + "." + role
        row = joined({role: actual[label]})
        records[case] = {"roles": [role], "calls": {role: audits[label]},
                         "user_sha256": digest(controls[label][0]["input"][1]),
                         "result": {"initial": row, "checked": row, "targets": {}}}
    return {"run": worker.name, "diagnostic": settings, "order": list(actual), "records": records,
            "session": current, "mapping": mapping, "measurements": metrics,
            "worker": {f: sha(worker / f) for f in ("launch.json", "started.json", "ended.json", "worker.pid",
                                                     "run.log", "exit-code")}}


def score(study, grades, users, key):
    """Standalone role assessments. A factual review can leave a worked inference to its assigned owner."""
    records = study["records"]
    if (digest(study) != grades["study_sha256"] or not grades["grader"].strip()
            or grades["reviews"].keys() != records.keys() or records.keys() != ROLES.keys()):
        raise ValueError("missing targeted grades or changed study")
    outcomes = {}
    for case, role in ROLES.items():
        record, grade = records[case], grades["reviews"][case]
        call = record["calls"][role]
        row = record["result"]["initial"]
        task = row["tasks"][role]
        if (record["roles"] != [role] or record["user_sha256"] != digest(users[case])
                or digest(record) != grade["record_sha256"] or not grade["basis"].strip()
                or grade["science"] not in SCIENCE or (not call["execution"] and grade["science"] != "incomplete")
                or any(type(grade[k]) is not bool for k in ("faithful", "educational"))
                or not isinstance(grade["auxiliary_errors"], list)
                or not all(isinstance(s, str) and s.strip() for s in grade["auxiliary_errors"])):
            raise ValueError("missing or unbound targeted assessment")
        drafts = assess_unused(record, grade["drafts"])
        locations = [f.get("location") for f in task["findings"]]
        wanted = list(required(key[case]))
        targets = locations == wanted or (role == "recorded_facts" and not locations
                                          and all(loc.startswith(("example/", "transfer/")) for loc in wanted))
        checks = {"execution": call["execution"], "record": task["verified"] and call["contract"] == "pass",
                  "faithful": grade["faithful"] and direct.faithful(record), "science": grade["science"] == "correct",
                  "grounded": grounded(grade), "educational": grade["educational"], "targets": targets,
                  "sufficient": len(drafts) == len(locations) and all(d["quality"] == "sufficient" for d in drafts)}
        outcomes[case] = {**checks, "passed": all(checks.values()), "drafts": drafts, "locations": locations}
    metrics = study["measurements"]
    totals = metrics["summary"]
    accounting = (metrics["api_usd"] == 0 and not metrics["server_tasks"]["issues"]
                  and bool(metrics["load_seconds"] and metrics["elapsed_seconds_including_waits"])
                  and totals["timed_calls"] == totals["execution_verified"] == totals["attempts"] == len(ROLES)
                  and all(metrics["server_memory"][k] is not None for k in
                          ("peak_vram_mib", "peak_rss_gib", "peak_process_swap_gib", "peak_host_swap_gib")))
    return {"study_sha256": digest(study), "grading_sha256": digest(grades), "outcomes": outcomes,
            "passed": sum(r["passed"] for r in outcomes.values()), "accounting": accounting}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--root", type=Path)
    source.add_argument("--archive", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--run", type=checked_name)
    cli.add_argument("--tokenizer", type=Path)
    cli.add_argument("--grade", action="store_true")
    args = cli.parse_args()
    os.umask(0o077)
    archive = args.archive or args.root / "reviewer-v8"
    if args.root:
        if (not args.out or args.out.exists() or args.out.name != "panel" or args.out.parent.parent != archive
                or args.tokenizer or args.run or args.grade):
            cli.error("use a new workstation worker directory")
        checked_name(args.out.parent.name)
    elif args.out or (args.grade and not args.run):
        cli.error("offline inspection requires a run to grade")
    tok = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(archive)
    settings, controls, old = prepare(archive, tok)
    directory = metadata(archive, read(archive / REFERENCE / "panel/selection.json")["comparison"]["runs"]["install"])
    print("Targeted diagnostic", digest(settings), settings["order"], flush=True)
    if args.root:
        execute(args.root, args.out, settings, controls, directory)
    elif args.run:
        study = inspect(archive / args.run, settings, controls, old, directory, tok)
        folder = archive / "reports-1214" / args.run
        if args.grade:
            if canonical(study) != canonical(read(folder / "study.json")):
                raise ValueError("study changed after inspection")
            scores = score(study, read(folder / "grades.json"), *cohort(archive, "four"))
            write(folder / "scores.json", scores)
            print("Passed", scores["passed"], "of", len(ROLES), "roles; accounting", scores["accounting"])
        else:
            folder.mkdir()
            write(folder / "study.json", study)
            print("For independent reading", digest(study))
            for case, record in study["records"].items():
                print(case, digest(record), record["result"]["initial"]["disposition"])


if __name__ == "__main__":
    main()
