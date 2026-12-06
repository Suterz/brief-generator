"""Replay exact sentences in small, independent semantic calls."""
from argparse import ArgumentParser
from pathlib import Path

from briefgen.contracts import ID, TEXT, choices, digest, obj, read, save, seq
from briefgen.reviewer_v8 import _group_packet, _quote_key, _synth, build_packet, sections_for
from briefgen.runtime import Calls


PROOF = obj(rule=TEXT, determinant=TEXT, alternative={"type": ["string", "null"]},
            alternative_status=choices("compatible", "excluded", "none"),
            witnesses=seq(obj(id=ID, quote=TEXT), 0, 3),
            verdict=choices("supported", "unsupported", "non_claim"), reason=TEXT)


def focused_packet(bundle, location, sentence_index):
    brief = bundle["brief"]
    packet = build_packet(bundle["request"], bundle["evidence"], brief)
    sections = sections_for(brief)
    index = next(i for i, row in enumerate(sections) if row["location"] == location)
    section = sections[index]
    group = _group_packet(packet, [section], packet["texts"])
    return {
        "claim": section["sentences"][sentence_index],
        "location": f"{location}[{sentence_index}]",
        "field": section["sentences"],
        "preceding_field": sections[index - 1]["sentences"] if index else [],
        "case": group["case_context"],
        "evidence": [{"id": span, "quote": packet["texts"][span]}
                     for span in group["evidence_ids"] if span in packet["texts"]],
    }


def check_proof(packet, proof):
    evidence = {row["id"]: _quote_key(row["quote"]) for row in packet["evidence"]}
    for row in proof["witnesses"]:
        quote = _quote_key(row["quote"])
        if row["id"] not in evidence or not quote or quote not in evidence[row["id"]]:
            raise ValueError(f"witness must be an exact authorized quotation: {row['id']}")
    if (proof["alternative_status"] == "none") != (proof["alternative"] is None):
        raise ValueError("use none with a null alternative, or classify the stated alternative")
    if proof["verdict"] == "supported" and (
            not proof["witnesses"] or proof["alternative_status"] == "compatible"):
        raise ValueError("support requires a cited rule and no compatible counterexample")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--tandem-root", required=True, type=Path)
    parser.add_argument("targets", nargs="+", help="kind:topic:section:sentence-index")
    args = parser.parse_args()
    manifest = read(args.cases)
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    results = {}
    with Calls.for_tandem(args.out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        for index, target in enumerate(args.targets, 1):
            kind, topic, location, sentence = target.split(":")
            bundle = read(args.root / manifest[kind][topic] / "bundle.json")
            packet = focused_packet(bundle, location, int(sentence))
            name = f"focused-{index:02d}-{topic}-{kind}"
            row = {"bundle_sha256": digest(bundle), "call": name}
            try:
                proof = call(name, _synth() / "semantic-focused-proof.md", packet, PROOF, 1000)
                row["proof"] = proof
                try:
                    check_proof(packet, proof)
                except ValueError as error:
                    row["first_contract_error"] = str(error)
                    corrected = {**packet, "contract_correction": {
                        "error": str(error), "previous_response": proof}}
                    retry_name = f"{name}-contract"
                    proof = call(retry_name, _synth() / "semantic-focused-proof.md", corrected, PROOF, 1000)
                    row.update(proof=proof, retry_call=retry_name)
                    check_proof(packet, proof)
                row["status"] = proof["verdict"]
            except (ValueError, RuntimeError) as error:
                row.update(status="reviewer_error", error=str(error))
            results[target] = row
            save(args.out / "summary.json", results)
            print(f"{target}: {row['status']}", flush=True)


if __name__ == "__main__":
    main()
