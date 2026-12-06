"""Test a single semantic judgment with distinct content and uncertainty outcomes."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path

from briefgen.contracts import ID, TEXT, canonical, choices, digest, obj, read, save, seq
from briefgen.runtime import Calls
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
    args = parser.parse_args()
    manifest = read(args.cases)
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
            messages = [{"role": "system", "content": SCOPE_REVIEW},
                        {"role": "user", "content": canonical(eligible).decode()}]
            result = transact(call, name, messages, schema, limit=1500)
            decision = assess(result, allowed)
            summary[name] = {"input_sha256": input_hash, "decision": decision,
                             "response": result.get("parsed"), "contract": result.get("response_contract")}
            save(args.out / "summary.json", summary)
            print(name, decision, flush=True)


if __name__ == "__main__":
    main()
