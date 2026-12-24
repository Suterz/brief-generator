"""Replay exact sentences in small, independent semantic calls."""
from argparse import ArgumentParser
from pathlib import Path

from briefgen.contracts import ID, TEXT, choices, digest, obj, read, save, seq
from briefgen.evidence_refs import quote_key, resolve_quote
from briefgen.educational_quality import check_bundle, check_manifest
from briefgen.proof_refs import validate_dependencies
from briefgen.reviewer_v8 import _group_packet, _synth, build_packet, sections_for
from briefgen.runtime import Calls, ModelResponseError


WITNESS = obj(id=ID, quote=TEXT)
RULES = obj(rules=seq(obj(relation=TEXT, conditions=seq(TEXT, 0, 6), witness=WITNESS), 1, 5))
def proof_schema(conditions, premises):
    premise_ref = {"enum": [None, *premises]}
    check = obj(status=choices("stated", "not_fixed", "not_required"), premise_id=premise_ref, reason=TEXT)
    return obj(claim_scope=TEXT, rule=TEXT, determinant=TEXT,
               condition_checks=obj(**dict.fromkeys(conditions, check)),
               alternative={"type": ["string", "null"]},
               alternative_status=choices("compatible", "excluded", "none"),
               witnesses=seq(WITNESS, 0, 3),
               verdict=choices("supported", "unsupported", "non_claim"), reason=TEXT)


def focused_packet(bundle, location, sentence_index):
    brief = bundle["brief"]
    packet = build_packet(bundle["request"], bundle["evidence"], brief)
    sections = sections_for(brief)
    index = next(i for i, row in enumerate(sections) if row["location"] == location)
    section = sections[index]
    group = _group_packet(packet, [section], packet["texts"])
    return {
        "question": bundle["request"]["question"],
        "claim": section["sentences"][sentence_index],
        "location": f"{location}[{sentence_index}]",
        "field": section["sentences"],
        "preceding_field": sections[index - 1]["sentences"] if index else [],
        "case": group["case_context"],
        "evidence": [{"id": span, "quote": packet["texts"][span]}
                     for span in group["evidence_ids"] if span in packet["texts"]],
    }


def check_witnesses(packet, witnesses):
    evidence = {row["id"]: row["quote"] for row in packet["evidence"]}
    for row in witnesses:
        if row["id"] not in evidence or resolve_quote(evidence[row["id"]], row["quote"]) is None:
            raise ValueError(f"witness must be an exact authorized quotation: {row['id']}")


def case_premises(packet):
    # Narrative fields and other conclusions are visible context, not premises.
    # This probe has no independent review receipts for intermediate claims.
    target = {"role": "target", "text": packet["claim"]}
    assumptions = packet["case"].get("example", {}).get("assumptions", "")
    nodes = {"target": target}
    if assumptions.strip() and f" {quote_key(target['text'])} " not in f" {quote_key(assumptions)} ":
        nodes["p1"] = {"role": "stipulated_assumption", "text": assumptions}
        validate_dependencies("target", nodes, ["p1"])
    return {key: node for key, node in nodes.items() if key != "target"}


def check_proof(packet, proof):
    check_witnesses(packet, proof["witnesses"])
    checks = proof["condition_checks"]
    if checks.keys() != packet["conditions"].keys():
        raise ValueError("check each supplied condition exactly once")
    for key, row in checks.items():
        premise = row["premise_id"]
        if (row["status"] == "stated" and premise not in packet["premises"]) or (
                row["status"] != "stated" and premise is not None):
            raise ValueError(f"{key}: choose a supplied premise only for a stated condition")
        if premise is not None:
            nodes = {"target": {"role": "target", "text": packet["claim"]}, **packet["premises"]}
            validate_dependencies("target", nodes, [premise])
    if (proof["alternative_status"] == "none") != (proof["alternative"] is None):
        raise ValueError("use none with a null alternative, or classify the stated alternative")
    if proof["verdict"] == "supported" and (
            not proof["witnesses"] or proof["alternative_status"] == "compatible"
            or any(row["status"] == "not_fixed" for row in checks.values())):
        raise ValueError("support requires a cited rule and no compatible counterexample")


def checked_call(call, name, skill, packet, schema, tokens, check, receipt):
    correction = None
    try:
        response = call(name, skill, packet, schema, tokens)
    except ModelResponseError as error:
        message = read(error.raw_path)["choices"][0].get("message", {})
        correction = {"error": str(error), "previous_response": message.get("content"),
                      "raw_response": error.raw_path.name}
    else:
        try:
            check(packet, response)
        except ValueError as error:
            correction = {"error": str(error), "previous_response": response}
    if correction:
        retry_name = f"{name}-contract"
        receipt.setdefault("contract_retries", []).append(
            {"call": retry_name, **{key: val for key, val in correction.items() if key != "previous_response"}})
        corrected = {**packet, "contract_correction": correction}
        response = call(retry_name, skill, corrected, schema, tokens)
        check(packet, response)
        name = retry_name
    return name, response


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--tandem-root", required=True, type=Path)
    parser.add_argument("targets", nargs="+", help="kind:topic:section:sentence-index")
    args = parser.parse_args()
    manifest = read(args.cases)
    check_manifest(manifest)
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    results = {}
    rule_packets = {}
    with Calls.for_tandem(args.out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        for index, target in enumerate(args.targets, 1):
            kind, topic, location, sentence = target.split(":")
            bundle = read(args.root / manifest[kind][topic] / "bundle.json")
            check_bundle(bundle)
            packet = focused_packet(bundle, location, int(sentence))
            name = f"focused-{index:02d}-{topic}-{kind}"
            row = {"bundle_sha256": digest(bundle), "call": name}
            try:
                sources = {key: packet[key] for key in ("question", "evidence")}
                key = digest(sources)
                if key not in rule_packets:
                    rule_name = f"source-rules-{index:02d}"
                    rule_name, extracted = checked_call(
                        call, rule_name, _synth() / "semantic-source-rules.md", sources, RULES, 1600,
                        lambda packet, result: check_witnesses(packet, [rule["witness"] for rule in result["rules"]]),
                        row,
                    )
                    rule_packets[key] = rule_name, {
                        f"r{i}": rule for i, rule in enumerate(extracted["rules"], 1)
                    }
                row["source_call"], rules = rule_packets[key]
                selection_name = f"{name}-select"
                selection = call(selection_name, _synth() / "semantic-select-rule.md",
                                 {"question": packet["question"], "claim": packet["claim"], "rules": rules},
                                 obj(ids=seq(choices(*rules), 1, 2), reason=TEXT), 350)
                row["selection_call"] = selection_name
                packet["source_rules"] = {key: rules[key]["relation"] for key in selection["ids"]}
                packet["conditions"] = {
                    f"{key}_c{i}": condition for key in packet["source_rules"]
                    for i, condition in enumerate(rules[key]["conditions"], 1)
                }
                packet["premises"] = case_premises(packet)
                row["call"], proof = checked_call(
                    call, name, _synth() / "semantic-focused-proof.md",
                    packet, proof_schema(packet["conditions"], packet["premises"]), 1700, check_proof, row,
                )
                row["proof"] = proof
                row["status"] = proof["verdict"]
            except (ValueError, RuntimeError) as error:
                row.update(status="reviewer_error", error=str(error))
            results[target] = row
            save(args.out / "summary.json", results)
            print(f"{target}: {row['status']}", flush=True)


if __name__ == "__main__":
    main()
