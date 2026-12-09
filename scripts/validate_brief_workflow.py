"""Evaluate the sealed claim controls through the qualified brief repair workflow."""
import argparse
from hashlib import sha256
import os
from pathlib import Path

from briefgen import semantic
from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from briefgen.educational_quality import evaluation_policy
from briefgen.repair_budget import ENVIRONMENT_KEY, LIMIT
from briefgen.reviewer_v8 import reviewer_fingerprint
from briefgen.runtime import Calls, sha
from scripts import evaluate_brief_workflow as workflow


def verify_full_run(directory, cases, policy):
    config = read(directory / "config.json")
    report = read(directory / "summary.json")
    labels = {f"{topic}-{kind}" for kind in ("accepted", "flawed") for topic in cases[kind]}
    if (len(labels) != 35 or config.get("schema_version") != "AutonomousBriefEvaluation/1"
            or config.get("benchmarks_sha256") != digest(cases)
            or config.get("evaluation_policy_sha256") != digest(policy)
            or config.get("review_profile") not in {"educational", "scoped"}
            or config.get("reviewer_sha256") != reviewer_fingerprint(config["review_profile"])
            or config.get("workflow_sha256") != sha(Path(workflow.__file__))
            or config.get("audit_skill_sha256") != sha(workflow.AUDIT_SKILL)
            or config.get("repair_sha256") != workflow.repair_fingerprint()
            or config.get("repair_limit") != LIMIT
            or report.get("config_sha256") != digest(config) or set(config["cases"]) != labels
            or not report["passed"] or not report["complete"] or set(report["cases"]) != labels
            or not all(workflow.clear_correct_release(row) for row in report["cases"].values())
            or report["metrics"]["verified_repairs"] < 1):
        raise ValueError("sealed validation requires a passing full autonomous workflow run")
    for label, result in report["cases"].items():
        if (read(directory / label / "result.json") != result
                or digest(read(directory / label / "outcome.json")) != result["outcome_sha256"]):
            raise ValueError(f"{label}: full workflow receipt no longer binds to the outcome")
    return config, report


def freeze_fixture(directory, packet):
    """Adapt the same synthetic claim and source strings into the ordinary brief contracts."""
    directory.mkdir()
    retrieval = directory / "retrieval"
    retrieval.mkdir()
    claim = packet["target_claim"]
    material = [{"id": f"premise-{i}", "status": "hypothetical", "text": text}
                for i, text in enumerate(packet["stipulated_assumptions"], 1)]
    material.extend({"id": f"lead-{i}", "status": "lead", "text": text}
                    for i, text in enumerate(packet["unverified_context_only"], 1))
    question = "What can a learner conclude from this record?"
    if packet["unverified_context_only"]:
        question += "\nUnverified background (not evidence):\n" + "\n".join(
            f"- {text}" for text in packet["unverified_context_only"])
    request = {
        "schema_version": "TopicRequest/1", "question": question,
        "audience": "General learners", "prior": "No specialist background assumed.",
        "objective": "Explain what follows at the scope of the supplied evidence.",
        "takeaway": None, "scope": ["Use only the supplied synthetic record and any explicit scenario premises."],
        "delivery": {"language": "English", "tone": "plain", "account": "qualification",
                     "duration_kind": "target", "min_seconds": 20, "max_seconds": 45},
        "material": material,
    }
    assignment = {"clarification": None, "requirements": [{"id": "req-1", "question": request["question"]}],
                  "searches": ["provided synthetic record", "stipulated case premises"]}
    sources, passages = [], []
    for row in packet["evidence"]:
        ref, text = row["id"], row["quote"]
        payload = text.encode()
        source_id = f"record-{ref}"
        page = f"urn:synthetic-control:{source_id}"
        checksum = sha256(payload).hexdigest()
        (retrieval / f"{checksum}.raw").write_bytes(payload)
        save(retrieval / f"r1-{source_id}.json",
             {"action": "document", "result": {"page": page, "sha256": checksum, "text": text}})
        sources.append({"id": source_id, "url": page, "publisher": "Synthetic control",
                        "retrieved_at": "sealed fixture", "raw_sha256": checksum, "text_sha256": checksum})
        passages.append({"id": ref, "source_id": source_id, "quote": text, "context": text,
                         "start": 0, "end": len(text), "requirements": ["req-1"]})
    evidence = {"schema_version": "EvidencePack/1", "request_sha256": digest(request),
                "assignment_sha256": digest(assignment), "sources": sources, "passages": passages,
                "material": material}
    bindings = [*packet["authorized_evidence_ids"],
                *(row["id"] for row in material if row["status"] == "hypothetical")]
    content = {
        "introduction": {"id": "intro", "explanation": "What does the record show?",
                         "fact_ids": ["f1"], "requires": []},
        "facts": [{"id": "f1", "proposition": claim, "scope": "The supplied case.",
                   "evidence_ids": bindings, "requirements": ["req-1"]}],
        "steps": [], "terms": [], "example": None, "transfer": None, "derivations": [],
        "visible_relationships": [],
        "conclusion": {"id": "conclusion", "explanation": claim, "fact_ids": ["f1"], "requires": ["intro"]},
    }
    brief = semantic.make_brief(request, evidence, content, 1)
    check_brief(request, evidence, brief, mechanical_only=True)
    verify_snapshots(evidence, retrieval)
    save(directory / "bundle.json", semantic.bundle_for(request, assignment, evidence, brief))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("full", "cases", "reserved", "tandem-root", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    cases = read(args.cases)
    policy = evaluation_policy(workflow.PROFILE, cases)
    config, report = verify_full_run(args.full, cases, policy)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "fixtures").mkdir()
    os.environ.pop(ENVIRONMENT_KEY, None)
    os.environ["BRIEFGEN_REPAIR_LIMIT"] = str(LIMIT)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    outcomes = {}
    with Calls.for_tandem(out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        if call.identity != config["model"]:
            raise ValueError("unseen validation must use the full run's exact runtime")
        commitment = read(args.reserved / "commitment.json")
        packets = read(args.reserved / "packets.json")
        if digest(packets) != commitment["packets_sha256"] or len(packets) != commitment["count"]:
            raise ValueError("unseen packets do not match the existing sealed commitment")
        save(out / "config.json", {"full_sha256": digest(report), "commitment": commitment,
                                   "model": call.identity, "validator_sha256": sha(Path(__file__))})
        for label, packet in sorted(packets.items()):
            directory = out / "fixtures" / label
            freeze_fixture(directory, packet)
            outcomes[label] = workflow.run_case(call, out / label, directory, None, profile=config["review_profile"])
    key = read(args.reserved / "evaluation-key.json")
    if digest(key) != commitment["key_sha256"] or set(key) != set(outcomes):
        raise ValueError("unseen key does not match the commitment and completed case set")
    scored = {}
    for label, item in key.items():
        expected = {"supported": "accept", "unsupported": "reject"}[item["expected"]]
        expected = policy["unseen_dispositions"].get(f"{item['family']}:{item['expected']}", expected)
        scored[label] = workflow.score_outcome(outcomes[label], expected)
    metrics = workflow.metrics(scored.values())
    passed = bool(scored) and all(workflow.clear_correct_release(row) for row in scored.values())
    save(out / "validation.json", {"passed": passed, "full_sha256": digest(report),
                                   "commitment": commitment, "cases": scored, "metrics": metrics})
    print(metrics, flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
