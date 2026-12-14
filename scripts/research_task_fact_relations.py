"""Isolate factual-action mistyping with source-relation findings rather than edit labels."""
import argparse
import json
import os
from pathlib import Path

from briefgen.contracts import read, save
from scripts.research_decomposed_reviewer import check_witnesses, checked_findings
from scripts.research_fixed_findings import decide, resolve_witness
from scripts.research_openai_baseline import reserve_and_run
from scripts.research_openai_r1 import final_text


RELATIONS = (
    "Keep the two CHECK lines. For the following findings, use only the relation formats below. "
    "CONTRADICTED is for a factual claim that would still be wrong if every relevant retained "
    "excerpt were already attached. Compare wording at its actual scope, including context and "
    "legitimate illustrative inferences; a source can substantiate a claim without using its exact "
    "wording. A missing clause in one excerpt is not a contradiction. If another retained excerpt "
    "supplies what is missing but the teaching is accurate, use COVERED_ELSEWHERE to document "
    "the observation without proposing a rewrite; the binding role independently certifies the edit.\n"
    "CONTRADICTED|claim ID|authorized source ID|short exact contradictory source quote|"
    "why it disproves the actual claim|replacement teaching text\n"
    "COVERED_ELSEWHERE|claim ID|retained unbound source ID|short exact supporting source quote|"
    "how it supports the unchanged wording\n"
    "Use CLEAR|reason if neither applies. Use WITHHOLD|reason for a material factual question "
    "the retained evidence genuinely cannot settle. Do not attach citations or flag optional precision."
)


def prepare(history, fresh):
    jobs, key = {}, {}
    for prior, cases in ((history, {"brief-01", "brief-06"}), (fresh, {"dev-01", "dev-05", "dev-06", "dev-08"})):
        archived = read(prior / "requests.json")
        grading = read(prior / "grading-key.json")
        for case in sorted(cases):
            label = f"{case}.recorded_facts"
            payload = archived[label]
            system, user = payload["input"]
            prefix, separator, _ = system["content"].partition("\n\nThen return CLEAR")
            if not separator:
                raise ValueError("expected the earlier four-role factual prompt")
            jobs[label] = {**payload, "input": [{**system, "content": prefix + "\n\n" + RELATIONS}, user]}
            key[case] = grading[case]
    return jobs, key


def relation_result(text, packet, *, presentation_quotes=False):
    if text.startswith(("CLEAR|", "WITHHOLD|")):
        return checked_findings(text, packet, "recorded_facts", role_contract=True)
    findings, observations = [], []
    clear_reason = None
    for line in text.splitlines():
        if presentation_quotes and line.startswith("CLEAR|") and line[6:].strip():
            if clear_reason is not None:
                raise ValueError("multiple factual verdicts")
            clear_reason = line[6:].strip()
            continue
        relation, loc, source, quote, rest = [part.strip() for part in line.split("|", 4)]
        binding = packet["citation_map"][loc]
        authorized = set().union(*binding.values())
        excerpt, = (row["quote"] for row in packet["retained_excerpts"] if row["id"] == source)
        offsets = resolve_witness(excerpt, quote, presentation_quotes=presentation_quotes)
        if offsets is None or not rest:
            raise ValueError("relation must cite a uniquely verifiable witness")
        if relation == "CONTRADICTED" and source in authorized:
            reason, replacement = [part.strip() for part in rest.split("|", 1)]
            if not reason or not replacement:
                raise ValueError("material action missing reason or replacement")
            findings.append({"kind": "material_correction", "location": loc, "source": source,
                             "reason": reason, "replacement": replacement, "witness_offsets": offsets})
        elif relation == "COVERED_ELSEWHERE" and source not in authorized:
            observations.append({"location": loc, "source": source, "reason": rest, "witness_offsets": offsets})
        else:
            raise ValueError("factual relation does not fit the source's authorization")
    if not (findings or observations):
        raise ValueError("empty source relation")
    if clear_reason is not None and findings:
        raise ValueError("CLEAR conflicts with a factual correction")
    return {"verified": True, "findings": findings, "binding_observations": observations,
            **({"clear_reason": clear_reason} if clear_reason is not None else {})}


def collect(out, jobs, *, presentation_quotes=False, result_file="task-results.json"):
    captures = read(out / "summary.json")["captures"]
    counts = read(out / "reservation.json")["counted"]
    results = {}
    for label, payload in jobs.items():
        capture = captures[label]
        row = {"verified": False, "status": capture["status"], "findings": []}
        if capture["scorable"] and capture["usage"]["input_tokens"] == counts[label]:
            packet = json.loads(payload["input"][1]["content"])
            try:
                verdict, checks = check_witnesses(final_text(read(out / f"{label}.response.json")), packet)
                row.update(relation_result(verdict, packet, presentation_quotes=presentation_quotes),
                           evidence_checks=checks)
            except (ValueError, KeyError) as error:
                row["protocol_error"] = str(error)
        results[label] = {"role_disposition": decide([row]), "result": row}
    save(out / result_file, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("historical", "fresh", "out", "ledger"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    jobs, key = prepare(args.historical, args.fresh)
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "requests.json", jobs)
    save(args.out / "grading-key.json", key)
    reserve_and_run(args.ledger, args.out, jobs)
    collect(args.out, jobs)


if __name__ == "__main__":
    main()
