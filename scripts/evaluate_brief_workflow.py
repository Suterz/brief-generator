"""Measure autonomous review and repair of frozen briefs, then blind-audit the outcome."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import sqlite3

from briefgen import repair_budget, semantic
from briefgen.contracts import TEXT, check_brief, choices, digest, obj, read, save, seq, verify_snapshots
from briefgen.educational_quality import check_bundle, evaluation_policy, expected_decision
from briefgen.repair_budget import ENVIRONMENT_KEY, repair_limit
from briefgen.reviewer_dual import claim_groups, claim_packet, claim_rows
from briefgen.reviewer_v8 import _synth, review_bundle, reviewer_fingerprint
from briefgen.runtime import Calls, sha
from scripts.compare_reviewer_runs import receipt_calls


PROFILE = "educational"
AUDIT_SKILL = _synth() / "brief-outcome-audit.md"
COVERAGE = obj(status=choices("clear", "materially_unclear", "uncertain"), reason=TEXT)


def repair_fingerprint():
    files = (Path(semantic.__file__), Path(repair_budget.__file__),
             _synth() / "semantic-repair.md", _synth() / "semantic-patch.md")
    return digest({path.name: sha(path) for path in files})


def isolated(call, out):
    out.mkdir(exist_ok=True)
    worker = Calls(out, call.runtime, call.weights, call.lease)
    worker.identity, worker.endpoint = call.identity, call.endpoint
    return worker


def source_fragments(texts):
    """Assign stable offsets before the audit; the model selects IDs instead of recopying text."""
    fragments = {}
    for source, text in sorted(texts.items()):
        words = list(re.finditer(r"\S+", text))
        for i in range(0, len(words), 72):
            start = words[max(0, i - 10)].start()
            end = words[min(len(words), i + 82) - 1].end()
            fragments[f"{source}:{i // 72 + 1}"] = {
                "span": source, "start": start, "end": end, "quote": text[start:end],
            }
    return fragments


def audit_schema(group, fragments, uncited):
    schemas = {}
    for row in group:
        authorized = [key for key, part in fragments.items() if part["span"] in row["authorized"]]
        schemas[row["id"]] = obj(
            status=choices("correct", "non_claim", "material_defect", "citation_gap", "uncertain"),
            anchors=seq(choices(*authorized) if authorized else TEXT, 0, min(2, len(authorized))),
            uncited_sources=seq(choices(*uncited) if uncited else TEXT, 0, min(2, len(uncited))),
            reason=TEXT)
    return schemas


def blind_audit(call, bundle):
    rows, texts, calculations = claim_rows(bundle["evidence"], bundle["brief"], educational=True)
    assessments, errors = {}, []
    coverage = {"status": "uncertain", "reason": "No complete explanation was audited."}
    content = bundle["brief"]["content"]
    answer = [content["introduction"]["explanation"], *[step["explanation"] for step in content["steps"]],
              content["conclusion"]["explanation"]]
    coverage_requested = False
    for i, group in enumerate(claim_groups(rows, texts, 18000, educational=True)):
        packet = claim_packet(group, texts, bundle["request"], calculations)
        packet["audience"] = bundle["request"].get("audience", "")
        fragments = source_fragments(packet.pop("authorized_excerpts") | packet.pop("checked_arithmetic"))
        packet["authorized_fragments"] = fragments
        schemas = audit_schema(group, fragments, sorted(packet["uncited_search_index"]))
        if not coverage_requested and any(row["id"].startswith("conclusion[") for row in group):
            packet["answer_for_clarity"] = answer
            schemas["answer_clarity"] = COVERAGE
            coverage_requested = True
        try:
            response = call(f"outcome-{i:02}", AUDIT_SKILL, packet, obj(**schemas), 2600)
        except (ValueError, RuntimeError, OSError) as error:
            errors.append({"group": i, "reason": str(error)})
            continue
        if "answer_clarity" in response:
            coverage = response["answer_clarity"]
        for row in group:
            loc = row["id"]
            judgment = response[loc]
            if judgment["status"] == "correct":
                if not judgment["anchors"]:
                    errors.append({"location": loc, "reason": "Correct verdict lacks an authorized anchor."})
                judgment = {**judgment, "witnesses": [fragments[key] for key in judgment["anchors"]]}
            elif judgment["status"] == "citation_gap" and not judgment["uncited_sources"]:
                errors.append({"location": loc, "reason": "Citation objection did not name a retained uncited source."})
                judgment = {**judgment, "status": "uncertain", "reported_status": "citation_gap"}
            elif judgment["status"] == "non_claim" and row["kind"] == "fact":
                errors.append({"location": loc, "reason": "A declared fact cannot bypass factual audit."})
            assessments[loc] = judgment
    statuses = {row["status"] for row in assessments.values()}
    decision = next((status for status in ("material_defect", "citation_gap") if status in statuses),
                    "uncertain" if errors or not assessments or "uncertain" in statuses else "correct")
    return {"decision": decision, "clarity": coverage, "assessments": assessments, "errors": errors,
            "bundle_sha256": digest(bundle), "model": call.identity, "skill_sha256": sha(AUDIT_SKILL)}


def repair_count(out):
    ledger = out / "repair-ledger.sqlite3"
    if not ledger.exists():
        return 0
    with closing(sqlite3.connect(f"{ledger.as_uri()}?mode=ro", uri=True)) as connection:
        return connection.execute("SELECT COUNT(*) FROM repairs").fetchone()[0]


def run_case(call, out, directory, expected, *, profile=PROFILE):
    out.mkdir(exist_ok=True)
    original = read(directory / "bundle.json")
    check_bundle(original)
    initial_dir, repair_dir, audit_dir = (out / step for step in ("initial", "repair", "audit"))
    terminal = out / "result.json"
    if terminal.exists():
        result = read(terminal)
        if result["original_sha256"] != digest(original) or (
                result["outcome_sha256"] != digest(read(out / "outcome.json"))):
            raise ValueError(f"{out.name}: saved outcome changed")
        return result
    request, evidence, assignment, draft = (original[key] for key in ("request", "evidence", "assignment", "brief"))
    verify_snapshots(evidence, directory / "retrieval")
    check_brief(request, evidence, draft, mechanical_only=True)
    initial_call = isolated(call, initial_dir)
    revisions = []

    def assess(run_out, worker, packet, candidate, label):
        if "reconsideration" in packet:
            raise semantic.Stop("reviewer_dispute", "Automated repair may not override an unresolved objection.")
        decision = review_bundle(run_out, worker, request, assignment, evidence, candidate, label, profile=profile)
        revisions.append({"label": label, "brief_sha256": digest(candidate), "decision": decision["decision"]})
        return decision

    def review_revision(run_out, worker, packet, candidate, label):
        receipt = assess(run_out, worker, packet, candidate, label)
        if receipt["decision"] not in {"accept", "reject", "repair"}:
            raise semantic.Stop(receipt["decision"], "Revised brief received no content verdict.")
        return receipt["findings"]

    initial = "reviewer_error"
    outcome = original
    released = False
    reason = ""
    try:
        first = assess(initial_dir, initial_call, {}, draft, "initial")
        initial = first["decision"]
        if initial == "accept":
            released = True
        elif initial in {"reject", "repair"} and first["findings"]:
            repair_call = isolated(call, repair_dir)
            retrieval = repair_dir / "retrieval"
            if not retrieval.is_symlink():
                retrieval.symlink_to((directory / "retrieval").resolve(), target_is_directory=True)
            if retrieval.resolve() != (directory / "retrieval").resolve():
                raise ValueError("Repair attempted to change the original retrieval snapshots.")
            outcome = semantic.run(repair_dir, repair_call, request, assignment, first["findings"],
                                   previous=original, candidate_reviewer=review_revision, frozen_research=True)
            if (any(outcome[key] != original[key] for key in ("request", "assignment", "evidence"))
                    or not revisions or revisions[-1]["decision"] != "accept"
                    or revisions[-1]["brief_sha256"] != digest(outcome["brief"])):
                raise ValueError("Release requires frozen evidence and a fresh acceptance of the repaired brief.")
            released = True
        else:
            reason = initial
    except (semantic.Stop, ValueError, RuntimeError, OSError) as error:
        reason = str(error)
    if not released:
        drafts = sorted(repair_dir.glob("content-brief-*.json"))
        outcome = {**original, "brief": read(drafts[-1])} if drafts else original
    save(out / "outcome.json", outcome)
    audit_call = isolated(call, audit_dir)
    try:
        check_brief(request, evidence, outcome["brief"], mechanical_only=True)
        audit = blind_audit(audit_call, outcome)
    except (ValueError, RuntimeError, OSError) as error:
        audit = {"decision": "uncertain", "clarity": {"status": "uncertain", "reason": str(error)},
                 "errors": [str(error)], "bundle_sha256": digest(outcome)}
    save(audit_dir / "audit.json", audit)
    # An unchanged frozen flawed input remains flawed even if the blind model misses it.
    unchanged = outcome["brief"]["content"] == draft["content"]
    costs = {phase: receipt_calls(folder) for phase, folder in
             (("initial", initial_dir), ("repair", repair_dir), ("audit", audit_dir))}
    result = {"original_sha256": digest(original), "outcome_sha256": digest(outcome),
              "initial_decision": initial, "revisions": revisions,
              "repair_attempts": repair_count(repair_dir), "changed_content": not unchanged,
              "released": released, "reason": reason, "blind_audit": audit["decision"],
              "final_clarity": audit["clarity"]["status"], "cost": costs}
    result = score_outcome(result, expected)
    save(terminal, result)
    return result


def score_outcome(result, expected):
    reference_defect = {"reject": "material_defect", "repair": "citation_gap"}.get(expected)
    if result["changed_content"]:
        reference_defect = None
    audit = result["blind_audit"]
    assessment = "material_defect" if audit == "material_defect" else reference_defect or audit
    return {**result, "initial_expected": expected, "known_unchanged_defect": reference_defect,
            "final_assessment": assessment}


def metrics(rows):
    phases = ("initial", "repair", "audit")
    totals = ("calls", "timed_calls", "unvalidated_responses", "wall_seconds", "prompt_tokens", "completion_tokens")
    return {
        "cases": len(rows),
        "initial_matches": sum(row["initial_decision"] == row["initial_expected"] for row in rows),
        "initial_material_false_accepts": sum(row["initial_decision"] == "accept"
                                             and row["initial_expected"] == "reject" for row in rows),
        "initial_unnecessary_rejections": sum(row["initial_decision"] in {"reject", "repair"}
                                               and row["initial_expected"] == "accept" for row in rows),
        "initial_withholds": sum(row["initial_decision"] == "withhold" for row in rows),
        "initial_reviewer_errors": sum(row["initial_decision"] == "reviewer_error" for row in rows),
        "repair_cases": sum(row["repair_attempts"] > 0 for row in rows),
        "repair_attempts": sum(row["repair_attempts"] for row in rows),
        "converged_repairs": sum(bool(row["repair_attempts"] and row["released"] and row["changed_content"])
                                 for row in rows),
        "verified_repairs": sum(bool(row["repair_attempts"] and row["released"] and row["changed_content"]
                                     and row["final_assessment"] == "correct") for row in rows),
        "correct_releases": sum(row["released"] and row["final_assessment"] == "correct" for row in rows),
        "clear_correct_releases": sum(clear_correct_release(row) for row in rows),
        "material_false_releases": sum(row["released"] and row["final_assessment"] == "material_defect" for row in rows),
        "citation_false_releases": sum(row["released"] and row["final_assessment"] == "citation_gap" for row in rows),
        "unresolved_releases": sum(row["released"] and row["final_assessment"] == "uncertain" for row in rows),
        "withheld": sum(not row["released"] for row in rows),
        "unnecessary_withholds": sum(not row["released"] and row["final_assessment"] == "correct" for row in rows),
        "cost": {phase: {key: round(sum(row["cost"][phase][key] for row in rows), 3)
                         for key in totals} for phase in phases},
    }


def clear_correct_release(row):
    return row["released"] and row["final_assessment"] == "correct" and row["final_clarity"] == "clear"


def pending_cases(previous, candidates, benchmark_hash, policy_hash):
    """Select unresolved outcomes, irrespective of the initial reviewer verdict."""
    config = read(previous / "config.json")
    summary = read(previous / "summary.json")
    labels = [label for label, _, _ in candidates]
    if (config["schema_version"] != "AutonomousBriefEvaluation/1"
            or config["benchmarks_sha256"] != benchmark_hash
            or config["evaluation_policy_sha256"] != policy_hash
            or summary["config_sha256"] != digest(config)
            or not set(summary["cases"]) <= set(config["cases"]) <= set(labels)):
        raise ValueError("previous results do not bind to this frozen benchmark and policy")
    unresolved = [case for case in candidates if case[0] in config["cases"]
                  and (case[0] not in summary["cases"]
                       or not clear_correct_release(summary["cases"][case[0]]))]
    return unresolved, digest(summary)


def evaluation_limit():
    if ENVIRONMENT_KEY in os.environ:
        raise ValueError("workflow evaluation requires independent per-case ledgers")
    return repair_limit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cases", "root", "tandem-root", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--only", default="", help="Comma-separated topic IDs, including both variants")
    selection.add_argument("--retry-from", type=Path,
                           help="Prior workflow run directory; rerun only unresolved case variants")
    parser.add_argument("--variant", choices=("accepted", "flawed"),
                        help="Restrict a development retry to one variant type")
    parser.add_argument("--review-profile", choices=("educational", "scoped"), default=PROFILE)
    args = parser.parse_args()
    if args.variant and not args.retry_from:
        parser.error("--variant requires --retry-from")
    cases = read(args.cases)
    policy = evaluation_policy(PROFILE, cases)
    only = set(args.only.split(",")) if args.only else set()
    candidates = [(f"{topic}-{kind}", relative, expected_decision(policy, kind, topic))
                  for kind in ("flawed", "accepted") for topic, relative in sorted(cases[kind].items())]
    selected = [case for case in candidates if not only or case[0].split("-", 1)[0] in only]
    previous_hash = None
    if args.retry_from:
        try:
            selected, previous_hash = pending_cases(args.retry_from, candidates, digest(cases), digest(policy))
        except (ValueError, OSError, KeyError) as error:
            parser.error(f"could not select unresolved cases: {error}")
        if args.variant:
            selected = [case for case in selected if case[0].endswith(f"-{args.variant}")]
        if not selected:
            parser.error("no unresolved cases in the previous run; a fresh full run uses no selection flag")
    if not selected or only - {topic for cohort in cases.values() for topic in cohort}:
        parser.error("selection contains no cases or unknown cases")
    limit = evaluation_limit()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    with Calls.for_tandem(out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        config = {"schema_version": "AutonomousBriefEvaluation/1", "model": call.identity,
                  "review_profile": args.review_profile, "reviewer_sha256": reviewer_fingerprint(args.review_profile),
                  "evaluation_policy_sha256": digest(policy),
                  "benchmarks_sha256": digest(cases), "workflow_sha256": sha(Path(__file__)),
                  "audit_skill_sha256": sha(AUDIT_SKILL), "repair_sha256": repair_fingerprint(),
                  "repair_limit": limit,
                  "root": str(args.root.resolve()), "cases": [label for label, _, _ in selected]}
        if previous_hash:
            config["retry_from_summary_sha256"] = previous_hash
        path = out / "config.json"
        if path.exists() and read(path) != config:
            raise ValueError("Workflow evaluation inputs changed; use a fresh directory.")
        save(path, config)
        results = {}
        for label, relative, expected in selected:
            result = run_case(call, out / label, args.root / relative, expected, profile=args.review_profile)
            results[label] = result
            summary = metrics(results.values())
            # Intermediate reviewer disagreement is diagnostic and never enters this decision.
            passed = (len(results) == len(selected) and summary["clear_correct_releases"] == len(selected)
                      and (bool(args.retry_from) or summary["verified_repairs"] > 0))
            save(out / "summary.json", {"complete": len(results) == len(selected), "passed": passed,
                                       "config_sha256": digest(config), "metrics": summary, "cases": results})
            print(label, result["initial_decision"], "repair attempts", result["repair_attempts"],
                  "released", result["released"], "final", result["final_assessment"], flush=True)


if __name__ == "__main__":
    main()
