"""Verify proposed omitted-variable examples with exact rational arithmetic."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path

from briefgen.arithmetic import check_invariance_pair
from briefgen.contracts import TEXT, canonical, choices, digest, obj, read, save, seq
from briefgen.runtime import Calls
from scripts.diagnose_reasoning import sample_gpu, transact


PROMPT = (
    "Look for omitted dependence in a quantitative claim. Transcribe an explicit source law "
    "as an arithmetic expression and separately transcribe the predictor from the target's "
    "actual wording. Use explicit multiplication and case-sensitive variable names. Identify "
    "only values the target fixes across the comparison, and applicable domain constraints. "
    "Propose two assignments having equal predictor values but different outcomes under the "
    "source law. Both assignments must satisfy the source domain and the stated case. "
    "A different outcome when the predictor also changes is not a counterexample. "
    "Do not invent a quantitative law absent from the evidence. If the comparison is not "
    "an omitted-dependence claim, return null. Do not return a prose verdict."
)
BINDING = obj(variable=TEXT, value=TEXT)
COMPARISON = obj(left=TEXT, operator=choices("=", "!=", "<", "<=", ">", ">="), right=TEXT)
WITNESS = obj(source=TEXT, predictor=TEXT, source_id=TEXT, fixed=seq(TEXT, 0, 8),
              assumptions=seq(COMPARISON, 0, 8), first=seq(BINDING, 1, 8), second=seq(BINDING, 1, 8))
SCHEMA = obj(witness={"anyOf": [WITNESS, {"type": "null"}]})


def verify(witness, authorized):
    if witness is None:
        return "not_formalized"
    if witness["source_id"] not in authorized:
        raise ValueError("formalization did not identify an authorized source unit")

    def bindings(rows):
        values = {row["variable"]: row["value"] for row in rows}
        if len(values) != len(rows) or not all(key.isidentifier() for key in values):
            raise ValueError("variable bindings must have unique identifiers")
        return values

    return check_invariance_pair(witness["source"], witness["predictor"],
                                 bindings(witness["first"]), bindings(witness["second"]),
                                 fixed=witness["fixed"], assumptions=witness["assumptions"])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    os.environ["BRIEFGEN_TANDEM_CONTEXT"] = "12288"
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    summary = {}
    with sample_gpu(args.out), Calls.for_tandem(args.out, args.root, lease).tandem(args.root) as call:
        for i, path in enumerate(args.inputs, 1):
            source = read(path)
            packet = json.loads(source["request"]["messages"][-1]["content"])
            name = f"numeric-{i:02d}"
            messages = [{"role": "system", "content": PROMPT},
                        {"role": "user", "content": canonical(packet).decode()}]
            receipt = transact(call, name, messages, SCHEMA, limit=1100)
            row = {"input_sha256": digest(source), "result": "reviewer_error"}
            if receipt["status"] == "complete" and receipt.get("response_contract") == "pass":
                try:
                    row["result"] = verify(receipt["parsed"]["witness"], {s["id"] for s in packet["evidence"]})
                except (ValueError, ArithmeticError) as error:
                    row["error"] = str(error)
            summary[name] = row
            save(args.out / "summary.json", summary)
            print(name, row["result"], flush=True)


if __name__ == "__main__":
    main()
