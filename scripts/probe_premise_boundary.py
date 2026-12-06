"""Replay saved countermodels with independent premise and outcome checks."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path

from briefgen.contracts import TEXT, canonical, choices, digest, obj, read, save
from briefgen.runtime import Calls
from scripts.diagnose_reasoning import sample_gpu, transact


PREMISE_PROMPT = (
    "That a proposed example has a particular parameter value does not mean the brief requires "
    "that value. Decide only whether a stated case assumption or scenario condition excludes "
    "the parameter change shown in the proposed case. There is no target conclusion to evaluate. "
    "Use excluded only if the supplied setup actually fixes the changed quantity or state in a "
    "way inconsistent with the proposal. A quantity can be fixed while a related quantity is free. "
    "If excluded, identify the supplied setup field that rules it out. If the setup does not fix "
    "the changed value, use admitted; use uncertain if the wording is genuinely ambiguous."
)
OUTCOME_PROMPT = (
    "Check three separate properties of the proposed alternative. For source_rule, decide whether "
    "its proposed outcome obeys or violates the authorized source rule. For claim_scope, decide "
    "whether the alternative lies within the target's own conditional wording and ordinary "
    "domain. For claim_outcome, state what the target would predict for these inputs and whether "
    "the alternative result agrees with or conflicts with that prediction. A change in a result "
    "can be exactly what the target predicts. Do not decide whether the alternative occurred or "
    "whether a surrounding hypothetical stipulates it; that is checked separately. Use uncertain "
    "for any property the packet does not let you decide."
)
CLAIM_EFFECT = obj(
    source_rule=choices("obeys", "violates", "uncertain"),
    claim_scope=choices("within", "outside", "uncertain"),
    claim_outcome=choices("agrees", "conflicts", "uncertain"),
    target_prediction=TEXT,
    reason=TEXT,
)


def admitted_case(proposal):
    a = proposal["case_matching_result"]
    b = proposal["case_changing_result"]
    return bool(a and b and proposal["changed_input"] and a.strip() != b.strip())


def combine(premise, effect, premise_fields):
    if any(row["status"] != "complete" or row.get("response_contract") != "pass"
           for row in (premise, effect)):
        return "reviewer_error"
    p, e = premise["parsed"], effect["parsed"]
    field = p["setup_field"]
    if (field is not None and field not in premise_fields) or (
            p["disposition"] == "excluded" and field is None):
        return "reviewer_error"
    checks = (p["disposition"], e["source_rule"], e["claim_scope"], e["claim_outcome"])
    if "uncertain" in checks:
        return "withhold"
    if checks == ("admitted", "obeys", "within", "conflicts"):
        return "counterexample_confirmed"
    return "counterexample_not_confirmed"


def model_messages(system, packet):
    return [{"role": "system", "content": system},
            {"role": "user", "content": canonical(packet).decode()}]


def main():
    parser = ArgumentParser(description=__doc__)
    for field in ("root", "source", "out"):
        parser.add_argument(f"--{field}", required=True, type=Path)
    args = parser.parse_args()
    os.environ["BRIEFGEN_TANDEM_CONTEXT"] = "12288"
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    summary = {}
    with sample_gpu(args.out), Calls.for_tandem(args.out, args.root, lease).tandem(args.root) as call:
        for file in sorted(args.source.glob("*-cases.json")):
            response = read(file)
            name = file.stem.removesuffix("-cases")
            proposal = response.get("parsed")
            row = {"proposal_sha256": digest(response), "result": "no_usable_proposal"}
            if proposal and admitted_case(proposal):
                original = read(file.with_suffix(".input.json"))["request"]
                packet = json.loads(original["messages"][-1]["content"])
                setup = {f"{kind}/{key}": value for kind, data in packet.get("case_setup", {}).items()
                         for key, value in data.items() if key in {"scenario", "assumptions"}}
                setup.update({f"stipulated/{i}": text
                              for i, text in enumerate(packet.get("stipulated_assumptions", ()))})
                change = {"changed_input": proposal["changed_input"],
                          "proposed_case": proposal["case_changing_result"]}
                premises = model_messages(PREMISE_PROMPT, {"setup": setup, **change})
                effects = model_messages(OUTCOME_PROMPT, {"claim": packet["target_claim"],
                                         "evidence": packet["evidence"], **change})
                scope_schema = obj(disposition=choices("admitted", "excluded", "uncertain"),
                                   setup_field={"enum": [None, *setup]}, reason=TEXT)
                scope = transact(call, f"{name}-premise", premises, scope_schema, limit=700)
                effect = transact(call, f"{name}-effect", effects, CLAIM_EFFECT, limit=700)
                row.update(result=combine(scope, effect, setup), premise=scope.get("parsed"),
                           effect=effect.get("parsed"))
            summary[name] = row
            save(args.out / "summary.json", summary)
            print(name, row["result"], flush=True)


if __name__ == "__main__":
    main()
