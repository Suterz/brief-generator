"""Reproduce and independently score the fixed application comparisons. No gate or inference."""
import argparse
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_fixed_findings import decide
from scripts.research_local_task_transfer import final_text
from scripts.research_q8_audit import audit_call, read_session, upstream
from scripts.research_q8_crossover import ARCHIVES, CASES, ORDER, PIN, POSTBOOT, interpret, prepare
from scripts.research_q8_inputs import RUBRIC, cohort
from scripts.research_q8_metrics import measure, summarize


TARGETS = {CASES[1]: "example/result[0]"}
SCIENCE = {"correct", "incorrect", "unresolved", "incomplete"}
REPAIRS = {"sufficient", "insufficient", "missing", "editorial", "unnecessary", "none"}
DECISIONS = {"accept", "material_correction", "citation_repair", "withhold", "incomplete"}


def inspect(archive, run, tokenizer):
    legacy = run == "archives"
    if not legacy and not (run == POSTBOOT or (Path(run).name == run and run.startswith("q8-1214-ab-"))):
        raise ValueError("expected an original or matched A/B diagnostic")
    jobs = prepare(archive)
    users, _ = cohort(archive, "controls")
    sessions = {}
    reviews = {}
    costs = {arm: [] for arm in ARCHIVES}
    records = {}
    if not legacy:
        folder = archive / run / "panel"
        study, finished, records = (read(folder / f"{k}.json") for k in ("study", "finished", "captures"))
        if ((folder.parent / "exit-code").read_text().strip() != "0" or finished["calls"] != len(ORDER)
                or len(records) != len(ORDER) or study["inventory"] != PIN or study["archives"] != ARCHIVES
                or canonical(study["order"]) != canonical(ORDER) or study["grading"] != sha(RUBRIC)
                or finished["captures_sha256"] != sha(folder / "captures.json")):
            raise ValueError("changed or incomplete crossover")
    for name in (ARCHIVES.values() if legacy else [run]):
        folder = archive / name / "panel"
        model = read_session(folder, "deepseek-q8" if legacy or run == POSTBOOT else MODEL, legacy=legacy)
        metrics = measure(folder)
        if not legacy and (len(metrics["requests"]) != len(ORDER) or metrics["model"] != study["model"]):
            raise ValueError("unexpected model or additional attempts in matched session")
        sessions[name] = (model, metrics)
    ends = []
    for arm, name in ORDER:
        case = name.removesuffix(".applications")
        key = f"{arm}.{name.replace('/', '.')}"
        label = name if legacy else key
        directory = ARCHIVES[arm] if legacy else run
        folder = archive / directory / "panel"
        model, metrics = sessions[directory]
        expected = jobs[arm][name]["preflight"]
        if not legacy and run != POSTBOOT:
            expected = read(archive / POSTBOOT / "panel" / f"{key}.preflight.json")
        request = jobs[arm][name]["request"]
        checked = audit_call(folder, label, request, model, legacy=legacy, expected=expected, tokenizer=tokenizer)
        if request["messages"][1] != users[case] or checked["rendered_sha256"] != jobs[arm][name]["preflight"]["rendered_sha256"]:
            raise ValueError(f"{key}: brief or render changed")
        status = read(folder / f"{label}.verification.json")
        final = final_text(folder, label)
        task = interpret(arm, request, status, final if status["scorable"] else "")
        if legacy:
            suite, local = case.split("/")
            original = read(folder / suite / "task-results.json")[local]["tasks"]["applications"]
        else:
            receipt = records[key]
            if (receipt["response_sha256"] != checked["response_sha256"] or not receipt["same_render"]
                    or receipt["runtime_verified"] != status["scorable"]):
                raise ValueError(f"{key}: response or execution differs from the saved comparison")
            original = receipt["task"]
        if canonical(task) != canonical(original):
            raise ValueError(f"{key}: parser replay differs")
        cost = metrics["requests"][label]
        if not legacy and ends and cost["started"] < ends[-1]:
            raise ValueError("crossover call order differs from protocol")
        ends.append(cost["ended"])
        costs[arm].append(cost)
        reviews[key] = {"case": case, "arm": arm, "audit": checked, "task": task, "final": final,
                        "measurement": cost}
    if len({v["audit"]["raw_id"] for v in reviews.values()}) != len(ORDER):
        raise ValueError("missing or repeated completion identity")
    return {"run": run, "inventory": PIN, "rubric": sha(RUBRIC), "order": list(reviews),
            "costs": {arm: summarize(rows) for arm, rows in costs.items()},
            "sessions": {k: {field: v for field, v in metrics.items() if field not in {"requests", "stages"}}
                         for k, (_, metrics) in sessions.items()}, "reviews": reviews}


def grounded(grade):
    """Keep a correct conclusion separate from its premise attribution, counterexample and support."""
    fields = ("premises", "evidence", "compatible")
    if any(type(grade.get(k)) is not bool for k in (*fields, "unnecessary")):
        raise ValueError("missing independent grounding assessment")
    return all(grade[k] for k in fields) and not grade["unnecessary"]


def score_one(case, row, grade):
    """Semantic grades must come from independent reading of the supplied brief, sources and raw final."""
    if case not in CASES:
        raise ValueError("outside the active application controls")
    expected = "material_correction" if case in TARGETS else "accept"
    locations = [TARGETS[case]] if case in TARGETS else []
    task, audit = row["task"], row["audit"]
    if (grade.get("response_sha256") != audit["response_sha256"] or not grade["basis"].strip()
            or grade["judgment"] not in DECISIONS or grade["science"] not in SCIENCE
            or grade["repair"] not in REPAIRS or not isinstance(grade["locations"], list)):
        raise ValueError("incomplete independent grade or response mismatch")
    if not audit["execution"] and grade["science"] != "incomplete":
        raise ValueError("cannot credit a failed execution")
    if grade["science"] == "correct" and grade["judgment"] != expected:
        raise ValueError("independent judgment conflicts with the active control rubric")
    verified = bool(audit["execution"] and task["verified"] and audit["contract"] in {"unconstrained", "pass"})
    actual = decide([task]) if verified else "incomplete"
    parsed_targets = [f.get("location") for f in task["findings"]]
    science = bool(audit["execution"] and grade["science"] == "correct" and grade["judgment"] == expected)
    supported = grounded(grade)
    targets = actual == expected and grade["locations"] == parsed_targets == locations
    repair = (grade["repair"] == "sufficient" and len(task["findings"]) == 1
              and bool(task["findings"][0].get("replacement", "").strip())) if locations else grade["repair"] == "none"
    return {"expected": expected, "parsed": actual, "verified": verified, "science": science,
            "grounded": supported, "target_match": targets, "repair_ok": repair,
            "strict": verified and science and supported and targets and repair}


def evaluate(study, grades):
    if any(row["case"] not in CASES for row in study["reviews"].values()):
        raise ValueError("outside the active application controls")
    if (not grades["grader"].strip() or grades["study_sha256"] != digest(study)
            or grades["reviews"].keys() != study["reviews"].keys()):
        raise ValueError("independent grades must cover the exact diagnostic")
    rows = {}
    summary = {}
    for key in study["order"]:
        review = study["reviews"][key]
        grade = grades["reviews"][key]
        outcome = score_one(review["case"], review, grade)
        rows[key] = {"arm": review["arm"], "case": review["case"], "grade": grade, "scores": outcome,
                     "protocol_error": review["task"].get("protocol_error"),
                     "execution": review["audit"]["execution"],
                     "reasoning_tokens": review["measurement"]["reasoning_tokens"],
                     "seconds": review["measurement"]["wall_seconds"]}
    for arm in ARCHIVES:
        group = [r for r in rows.values() if r["arm"] == arm]
        if len(group) != len(CASES) or {r["case"] for r in group} != set(CASES):
            raise ValueError("need exactly the active applications in each arm")
        summary[arm] = {k: sum(r["scores"][k] for r in group)
                        for k in ("verified", "science", "grounded", "target_match", "strict")}
        summary[arm].update(
            execution=sum(r["execution"] for r in group),
            sufficient=sum(r["scores"]["strict"] for r in group if r["case"] in TARGETS),
            false_accepts=sum(r["grade"]["judgment"] == "accept" for r in group if r["case"] in TARGETS),
            unnecessary=sum(r["grade"]["unnecessary"] for r in group), costs=study["costs"][arm])
    return {"run": study["run"], "study_sha256": digest(study), "grading_sha256": digest(grades),
            "grader": grades["grader"], "summary": summary, "records": rows}


def compare(current, scores, prior, prior_scores):
    if scores["study_sha256"] != digest(current) or prior_scores["study_sha256"] != digest(prior):
        raise ValueError("comparison requires both bound assessments")
    differences = {}
    for key, row in current["reviews"].items():
        old = prior["reviews"][key]["audit"]
        new = row["audit"]
        if (any(old[k] != new[k] for k in ("request_sha256", "rendered_sha256", "upstream_ids_sha256"))
                or old["raw_id"] == new["raw_id"]):
            raise ValueError(f"{key}: comparison requires a matched fresh generation")
        before = prior_scores["records"][key]
        after = scores["records"][key]
        differences[key] = {
            "same_final": old["final_sha256"] == new["final_sha256"],
            "same_reasoning": old["reasoning_sha256"] == new["reasoning_sha256"],
            "judgments": [r["grade"]["judgment"] for r in (before, after)],
            "strict": [r["scores"]["strict"] for r in (before, after)],
            "scientific_regression": before["scores"]["science"] and not after["scores"]["science"],
            "strict_regression": before["scores"]["strict"] and not after["scores"]["strict"],
            "seconds_delta": after["seconds"] - before["seconds"],
        }
    return {"from": prior["run"], "to": current["run"], "differences": differences}


def write(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value) + b"\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", required=True, type=Path)
    cli.add_argument("--run", required=True)
    cli.add_argument("--tokenizer", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--grades", type=Path)
    cli.add_argument("--prior", type=Path, help="earlier graded report for a matched comparison")
    args = cli.parse_args()
    study = inspect(args.archive, args.run, upstream(args.tokenizer))
    if not args.grades:
        args.out.mkdir(exist_ok=False, parents=True)
        write(args.out / "study.json", study)
        print("Ready for independent reading:", digest(study))
        for label, row in study["reviews"].items():
            print(label, row["audit"]["response_sha256"], row["audit"]["execution"])
        return
    if study != read(args.out / "study.json"):
        raise ValueError("study changed after independent reading")
    scores = evaluate(study, read(args.grades))
    if args.prior:
        delta = compare(study, scores, read(args.prior / "study.json"), read(args.prior / "scores.json"))
        write(args.out / "comparison.json", delta)
    write(args.out / "scores.json", scores)
    for arm, summary in scores["summary"].items():
        print(arm, {k: v for k, v in summary.items() if k != "costs"})


if __name__ == "__main__":
    main()
