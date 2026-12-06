"""Replay exact sentences in small, independent semantic calls."""
from argparse import ArgumentParser
from pathlib import Path

from briefgen.contracts import ID, TEXT, choices, digest, obj, read, save, seq
from briefgen.reviewer_v8 import _group_packet, _quote_key, _synth, build_packet, sections_for
from briefgen.runtime import Calls


WITNESS = obj(id=ID, quote=TEXT)
RULES = obj(rules=seq(obj(relation=TEXT, conditions=seq(TEXT, 0, 6), witness=WITNESS), 1, 5))
CONDITION = obj(status=choices("stated", "not_fixed", "not_required"),
                case_quote={"type": "string", "maxLength": 260}, reason=TEXT)


def proof_schema(conditions):
    return obj(rule=TEXT, determinant=TEXT,
               condition_checks=obj(**dict.fromkeys(conditions, CONDITION)),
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
    evidence = {row["id"]: _quote_key(row["quote"]) for row in packet["evidence"]}
    for row in witnesses:
        quote = _quote_key(row["quote"])
        if row["id"] not in evidence or not quote or f" {quote} " not in f" {evidence[row['id']]} ":
            raise ValueError(f"witness must be an exact authorized quotation: {row['id']}")


def check_proof(packet, proof):
    check_witnesses(packet, proof["witnesses"])
    checks = proof["condition_checks"]
    if checks.keys() != packet["conditions"].keys():
        raise ValueError("check each supplied condition exactly once")
    quoted_case = [packet["claim"], *packet["field"], *packet["preceding_field"]]
    for case in packet["case"].values():
        quoted_case.extend(value for value in case.values() if isinstance(value, str))
    for key, row in checks.items():
        if row["status"] == "stated":
            quote = _quote_key(row["case_quote"])
            if not quote or not any(f" {quote} " in f" {_quote_key(text)} " for text in quoted_case):
                raise ValueError(f"{key}: stated condition requires an exact case quotation")
    if (proof["alternative_status"] == "none") != (proof["alternative"] is None):
        raise ValueError("use none with a null alternative, or classify the stated alternative")
    if proof["verdict"] == "supported" and (
            not proof["witnesses"] or proof["alternative_status"] == "compatible"
            or any(row["status"] == "not_fixed" for row in checks.values())):
        raise ValueError("support requires a cited rule and no compatible counterexample")


def checked_call(call, name, skill, packet, schema, tokens, check, receipt):
    response = call(name, skill, packet, schema, tokens)
    try:
        check(packet, response)
    except ValueError as error:
        retry_name = f"{name}-contract"
        receipt.setdefault("contract_retries", []).append({"call": retry_name, "error": str(error)})
        corrected = {**packet, "contract_correction": {"error": str(error), "previous_response": response}}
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
    args.out.mkdir(parents=True, exist_ok=True)
    lease = Path.home() / "ai/storyboard-build/v2/gpu.lock"
    results = {}
    rule_packets = {}
    with Calls.for_tandem(args.out, args.tandem_root, lease).tandem(args.tandem_root) as call:
        for index, target in enumerate(args.targets, 1):
            kind, topic, location, sentence = target.split(":")
            bundle = read(args.root / manifest[kind][topic] / "bundle.json")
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
                row["call"], proof = checked_call(
                    call, name, _synth() / "semantic-focused-proof.md",
                    packet, proof_schema(packet["conditions"]), 1700, check_proof, row,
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
