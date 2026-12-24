"""Replay the two C diagnostic phases and bind independent transcription grades to the sealed science."""
import argparse
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_fixed_findings import decide
from scripts.research_local_task_transfer import final_text
from scripts.research_q8_audit import audit_call, check_sequence, read_session, upstream
from scripts.research_q8_capture import body
from scripts.research_q8_comparison import TARGETS, grounded, write
from scripts.research_q8_inputs import check_packet, check_policy
from scripts.research_q8_metrics import measure
from scripts.research_q8_plain import extraction_job, proof_gaps
from scripts.research_q8_plain_screen import (
    CASES, PIN, PLAIN_SHA, REVERSE, RUBRIC, SCOPES, check_inventory, extraction_record, freeze, jobs_for,
    prior_science, sufficient_draft,
)


FIDELITY = ("coverage", "judgments", "qualifications", "references", "corrections", "disagreements", "no_invention")


def fidelity_grade(assessment, response_sha256):
    if (not assessment["basis"].strip() or assessment["response_sha256"] != response_sha256
            or any(type(assessment[k]) is not bool for k in FIDELITY)
            or assessment["faithful"] is not all(assessment[k] for k in FIDELITY)
            or (response_sha256 is None and assessment["faithful"])):
        raise ValueError("incomplete, contradictory or unbound extraction grade")
    return assessment["faithful"]


def inventory_difference(expected, transcript):
    """Compare the independently inventoried actions. Passage grouping can legitimately differ."""
    def signature(observations):
        judgments, actions = set(), []
        for item in observations:
            role, kind = item["role"], item["kind"]
            if kind == "context":
                continue
            judgments.add((role, kind))
            if kind in {"material", "citation", "binding_observation"}:
                action = {"role": role, "kind": kind, "location": item.get("location"),
                          "replacements": sorted(item.get("replacements", ()))}
                if role == "recorded_facts" or kind != "material":
                    action.update(source=item.get("source"), source_quote=item.get("source_quote"))
                actions.append(action)
        return {"judgments": sorted([list(x) for x in judgments]), "actions": sorted(actions, key=canonical)}

    recorded = signature({**item, "role": role} for role, review in expected.items()
                         for item in review["observations"])
    indexed = signature(transcript)
    return {} if recorded == indexed else {"inventory": recorded, "extracted": indexed}


def extracted_actions(tasks):
    """Ignore presentation order, never the identity of the reviewer or an individual proposal."""
    actions = []
    for role, task in tasks.items():
        for field in ("findings", "binding_observations"):
            for item in task.get(field, ()):
                actions.append({"role": role, "field": field, "kind": item["kind"],
                                "location": item.get("location"), "source": item.get("source"),
                                "witness": item.get("witness_offsets"),
                                "replacements": sorted(item.get("replacement_options", []))})
    return sorted(actions, key=canonical)


def inspect(archive, run, tokenizer, *, prior=None):
    check_policy()
    if Path(run).name != run or not run.startswith("q8-1214-c-"):
        raise ValueError("expected a C diagnostic")
    worker = archive / run
    folder = worker / "panel"
    study, finished, frozen, inventory, captures = (read(folder / f"{k}.json") for k in (
        "study", "finished", "science", "science-grades", "extractions"))
    phase = study["phase"]
    if (phase not in {"applications", "remaining"} or (phase == "remaining") != bool(prior)
            or (prior and (Path(prior).name != prior or prior == run or not prior.startswith("q8-1214-c-")))):
        raise ValueError("missing or unexpected earlier C diagnostic")
    packets, jobs = jobs_for(archive, phase)
    previous = prior_science(archive / prior / "panel", archive) if prior else {}
    previous_grades = read(archive / prior / "panel/science-grades.json")["reviews"] if prior else {}
    seal = freeze(folder, jobs)
    check_inventory(seal, inventory)
    ready = read(worker / "science-ready.json")
    if ((worker / "exit-code").read_text().strip() != "0" or frozen != seal or digest(seal) != ready["science_sha256"]
            or study["order"] != list(jobs) or study["controls"] != PIN or study["scientific_plan"] != PLAIN_SHA
            or study["rubric"] != sha(RUBRIC) or study["prior_records"] != digest(previous)
            or (Path(study["prior"]).parent.name if study["prior"] else None) != prior
            or finished["science_calls"] != len(jobs) or finished["science_grades_sha256"] != digest(inventory)
            or finished["extraction_sha256"] != sha(folder / "extractions.json")):
        raise ValueError("incomplete, ungraded or changed diagnostic study")
    model, metrics = read_session(folder, MODEL), measure(folder)
    calls = {label: audit_call(folder, label, body(job["input"]), model, tokenizer=tokenizer)
             for label, job in jobs.items()}
    if any((metrics["requests"][label]["ended"] or 0) > ready["epoch"] for label in calls):
        raise ValueError("science inventory preceded a scientific answer")
    records = {**previous, **seal["records"]}
    gaps = {label: proof_gaps(check_packet(packets[row["case"]]), row["role"], "".join(row["passages"].values()))
            for label, row in records.items()}
    orders = [(case, False) for case in CASES] + ([(case, True) for case in REVERSE] if prior else [])
    results = {}
    for case, reverse in orders:
        roles = tuple(SCOPES) if prior else ("applications",)
        rows = {k: records[f"{case}.{k}".replace("/", ".")] for k in (roles[::-1] if reverse else roles)}
        label = case.replace("/", ".") + (".reverse" if reverse else ".extract")
        if any(not row["scorable"] for row in rows.values()):
            results[label] = {"skipped": "incomplete scientific execution"}
            continue
        finals = {role: "".join(row["passages"].values()) for role, row in rows.items()}
        if any(digest(finals[role]) != row["final_sha256"] for role, row in rows.items()):
            raise ValueError("an extraction did not use the exact sealed answer")
        job = extraction_job(finals)
        request = body(job["input"], schema=job["schema"], extraction=True)
        audit = audit_call(folder, label, request, model, tokenizer=tokenizer)
        calls[label] = audit
        started = metrics["requests"][label]["started"]
        if started is not None and started < ready["epoch"]:
            raise ValueError("premature extraction")
        status = read(folder / f"{label}.verification.json")
        text = final_text(folder, label) if status["scorable"] else ""
        results[label] = extraction_record(status, text, finals, check_packet(packets[case]), audit["response_sha256"])
    if (canonical(results) != canonical(captures) or len(calls) - len(jobs) != finished["extraction_calls"]
            or study["budget"] != (9 if prior else 4) or len(calls) > study["budget"]):
        raise ValueError("unexpected extraction results or diagnostic call count")
    check_sequence(metrics, calls)
    return {"run": run, "phase": phase, "prior": prior, "science_sha256": digest(seal),
            "science_grades_sha256": digest(inventory), "extraction_sha256": finished["extraction_sha256"],
            "science": inventory["reviews"], "previous_science": previous_grades,
            "science_grader": inventory["grader"], "records": records, "proof_gaps": gaps,
            "order": list(calls), "audits": calls, "measurements": metrics, "extractions": captures}


def evaluate(study, grades):
    extracts = study["extractions"]
    if any(label.rsplit(".", 1)[0].replace(".", "/", 1) not in CASES
           for field in ("extractions", "science", "previous_science") for label in study[field]):
        raise ValueError("outside the active application controls")
    if (grades["study_sha256"] != digest(study) or grades["extraction_sha256"] != study["extraction_sha256"]
            or not grades["grader"].strip() or grades["reviews"].keys() != extracts.keys()):
        raise ValueError("independent fidelity grades must cover this exact study")
    outcomes = {}
    inventories = {**study["previous_science"], **study["science"]}
    if study["proof_gaps"].keys() != inventories.keys():
        raise ValueError("missing original scientific coverage checks")
    for label, row in extracts.items():
        case = label.rsplit(".", 1)[0].replace(".", "/", 1)
        audit = study["audits"].get(label, {})
        grade = grades["reviews"][label]
        faithful = fidelity_grade(grade, audit.get("response_sha256"))
        if faithful and not audit.get("execution"):
            raise ValueError("no credit for an incomplete extraction")
        expected_roles = ("applications",) if study["phase"] == "applications" else tuple(SCOPES)
        originals = {role: inventories[f"{case}.{role}".replace("/", ".")] for role in expected_roles}
        gaps = {role: study["proof_gaps"][f"{case}.{role}".replace("/", ".")] for role in expected_roles}
        difference = inventory_difference(originals, row.get("transcript", ()))
        tasks = row.get("tasks", row.get("candidate", {}).get("tasks", {}))
        verified = (set(tasks) == set(expected_roles) and all(task["verified"] for task in tasks.values())
                    and not any(gaps.values()))
        expected = "material_correction" if case in TARGETS else "accept"
        decision = row["candidate"]["disposition"] if "candidate" in row else (
            decide(tasks.values()) if tasks else "incomplete")
        actions = extracted_actions(tasks)
        targets = {item["location"] for item in actions if item["field"] == "findings"}
        mapped = decision == expected and targets == ({TARGETS[case]} if case in TARGETS else set())
        outcomes[label] = {
            "case": case, "faithful": faithful, "execution": audit.get("execution", False),
            "transcribed": "transcript" in row, "validated": verified, "mapped": mapped, "decision": decision,
            "actions": actions, "basis": grade["basis"], "inventory_difference": difference,
            "proof_gaps": {role: missing for role, missing in gaps.items() if missing},
            "failure": row.get("skipped") or row.get("transcription_error") or row.get("validation_error"),
        }
    stable = {}
    for label, result in outcomes.items():
        if label.endswith(".reverse"):
            forward = outcomes[label.removesuffix(".reverse") + ".extract"]
            stable[result["case"]] = (result["decision"] == forward["decision"]
                                      and result["actions"] == forward["actions"])
    science = study["science"]
    correct = sum(row["science"] == "correct" for row in science.values())
    supported = sum(grounded(row) for row in science.values())
    sufficient = sum(sufficient_draft(row) for row in science.values())
    execution = all(row["execution"] and row["contract"] in {"pass", "unconstrained"}
                    for row in study["audits"].values())
    complete = all(row["execution"] and row["transcribed"] and row["validated"] and row["faithful"]
                   and row["mapped"] and not row["inventory_difference"] for row in outcomes.values())
    return {"study_sha256": digest(study), "grading_sha256": digest(grades), "grader": grades["grader"],
            "science_correct": correct, "grounded": supported, "science_calls": len(science),
            "sufficient_raw_proposals": sufficient,
            "extractions": outcomes, "order_stable": stable, "execution": execution,
            "screen_passed": (execution and correct == supported == len(science) and complete and all(stable.values())
                              and (len(science), len(outcomes), len(stable)) ==
                              ((2, 2, 0) if study["phase"] == "applications" else (6, 3, 1)))}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--run", required=True)
    cli.add_argument("--prior", help="initial application screen for the remaining roles")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--tokenizer", type=Path, required=True)
    cli.add_argument("--grades", type=Path)
    args = cli.parse_args()
    study = inspect(args.archive, args.run, upstream(args.tokenizer), prior=args.prior)
    if not args.grades:
        args.out.mkdir(exist_ok=False, parents=True)
        write(args.out / "study.json", study)
        print("Independent fidelity assessment:", digest(study), study["extraction_sha256"])
        for label, row in study["extractions"].items():
            print(label, study["audits"].get(label, {}).get("response_sha256"),
                  row.get("skipped") or row.get("transcription_error") or row.get("validation_error") or "")
        return
    if read(args.out / "study.json") != study:
        raise ValueError("receipts changed after reading")
    grades = read(args.grades)
    result = evaluate(study, grades)
    write(args.out / "scores.json", result)
    print("Correct science", result["science_correct"], "/", result["science_calls"],
          "faithful", sum(v["faithful"] for v in result["extractions"].values()),
          "/", len(result["extractions"]), "screen passed", result["screen_passed"])


if __name__ == "__main__":
    main()
