"""Test a single semantic judgment with distinct content and uncertainty outcomes."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path

from briefgen.contracts import ID, TEXT, canonical, choices, digest, obj, read, save, seq
from briefgen.runtime import Calls
from briefgen.educational_quality import check_manifest
from scripts.diagnose_reasoning import TARGETS, messages_for, sample_gpu, transact


SCOPE_REVIEW = (
    "Check the target at its actual scope against the authorized source units and any explicit "
    "hypothetical setup. Other statements are context, not established observations. First identify "
    "the governing relationship and the conditions that matter. A known condition of the general "
    "rule is not proof that the condition holds in this case. Do not silently add a condition to "
    "the target. If it follows only after an additional premise or restriction, choose requires_premise "
    "and name that premise. A conditional already stated does not assert its antecedent occurred. "
    "Accept ordinary terminology or geometry that follows from the evidence, without demanding "
    "identical source wording. Use supported only if the whole claim follows as written, "
    "contradicted for a conflict with evidence, and uncertain when the available information "
    "does not let you decide. Choose only identifiers listed in evidence."
)
DISPOSITIONS = {"supported": "accept", "requires_premise": "reject",
                "contradicted": "reject", "uncertain": "withhold"}

COUNTERMODEL_REVIEW = (
    "Generate two concrete cases for testing the target, not a verdict. First describe a "
    "normal case in which the cited rule yields the proposed result. Then try a different normal "
    "case with the same explicitly fixed inputs but a different value for a still-free input, "
    "giving a different result. Check that both cases obey the cited rule. Do not change a "
    "stipulated premise, definition, relevant objects, measurement, or stated scope. For "
    "reported events, a possible history consistent with the record may be a counterexample. "
    "Use null if you cannot produce a credible case. Do not treat your examples as evidence."
)
COMPARISON_SCHEMA = obj(
    case_matching_result={"type": ["string", "null"]},
    case_changing_result={"type": ["string", "null"]},
    changed_input={"type": ["string", "null"]},
)
USE_COUNTERMODEL = (
    " A separate call supplied possible cases under candidate_cases. They are hypotheses, "
    "not evidence. Check independently whether the proposed different result obeys the cited "
    "rule, changes only unspecified inputs, and defeats the exact claim. If the case really "
    "does so, identify the added premise needed for support. A definition, a stated "
    "restriction, or the ordinary scope of the question can rule out a purported alternative."
)


def assess(receipt, allowed):
    if receipt["status"] != "complete" or receipt.get("response_contract") != "pass":
        return "reviewer_error"
    result = receipt["parsed"]
    ids = result["evidence_ids"]
    if len(set(ids)) != len(ids) or not set(ids) <= allowed:
        return "reviewer_error"
    status, gap = result["status"], result["missing_premise"]
    if status == "supported" and (not ids or gap is not None):
        return "reviewer_error"
    if status == "requires_premise" and not (gap and gap.strip()):
        return "reviewer_error"
    return DISPOSITIONS[status]


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("root", "cases", "development", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--countermodels", action="store_true")
    args = parser.parse_args()
    manifest = read(args.cases)
    check_manifest(manifest)
    cases = []
    for i, (kind, topic, location, sentence) in enumerate(TARGETS, 1):
        bundle = read(args.root / manifest[kind][topic] / "bundle.json")
        packet = json.loads(messages_for(bundle, location, sentence)[1]["content"])
        cases.append((f"frozen-{i:02d}", packet, digest(bundle)))
    controls = read(args.development)
    cases.extend((f"development-{name}", packet, digest(packet)) for name, packet in controls.items())
    os.environ["BRIEFGEN_TANDEM_CONTEXT"] = "12288"
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    summary = {}
    with sample_gpu(args.out), Calls.for_tandem(args.out, args.root, lease).tandem(args.root) as call:
        for name, packet, input_hash in cases:
            all_ids = {row["id"] for row in packet["evidence"]}
            allowed = set(packet.get("authorized_evidence_ids", all_ids))
            eligible = {**packet, "evidence": [row for row in packet["evidence"] if row["id"] in allowed]}
            schema = obj(relationship=TEXT, conditions=seq(TEXT, 0, 8),
                         evidence_ids=seq(choices(*sorted(allowed)) if allowed else ID, 0, len(allowed)),
                         status=choices(*DISPOSITIONS), missing_premise={"type": ["string", "null"]},
                         rationale=TEXT)
            instructions = SCOPE_REVIEW
            if args.countermodels:
                proposal_name = f"{name}-cases"
                planning = [{"role": "system", "content": COUNTERMODEL_REVIEW},
                            {"role": "user", "content": canonical(eligible).decode()}]
                proposal = transact(call, proposal_name, planning, COMPARISON_SCHEMA, limit=1000)
                if proposal["status"] != "complete" or proposal.get("response_contract") != "pass":
                    summary[name] = {"input_sha256": input_hash, "decision": "reviewer_error",
                                     "phase": "countermodel_generation", "proposal": proposal_name}
                    save(args.out / "summary.json", summary)
                    print(name, "reviewer_error in countermodel generation", flush=True)
                    continue
                eligible["candidate_cases"] = proposal["parsed"]
                instructions += USE_COUNTERMODEL
            messages = [{"role": "system", "content": instructions},
                        {"role": "user", "content": canonical(eligible).decode()}]
            result = transact(call, name, messages, schema, limit=1500)
            decision = assess(result, allowed)
            summary[name] = {"input_sha256": input_hash, "decision": decision,
                             "response": result.get("parsed"), "contract": result.get("response_contract")}
            save(args.out / "summary.json", summary)
            print(name, decision, flush=True)


if __name__ == "__main__":
    main()
