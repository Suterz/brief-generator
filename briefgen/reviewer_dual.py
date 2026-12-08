"""Two independent semantic decisions on the same bounded claim packet."""
from .contracts import ID, TEXT, check_equation, choices, digest, obj, save, seq
from .reviewer_scoped import brief_graph
from .reviewer_v8 import _add, _content_tokens, _skill_sha, _span_texts, _synth, sections_for
from .runtime import ModelOutputLimit, ModelResponseError


SUPPORT = ("supported", "unsupported", "uncertain", "non_claim")
CHALLENGE = ("clear", "missing_premise", "contradiction", "counterexample", "uncertain")


def claim_groups(rows, texts, budget):
    group, used, size = [], set(), 0
    for row in rows:
        refs = set(row["authorized"])
        characters = len(row["text"]) + sum(len(value) for value in row.get("case", {}).values())
        added = sum(len(texts[ref]) for ref in refs - used)
        if group and (len(group) == 6 or size + characters + added > budget):
            yield group
            group, used, size = [], set(), 0
            added = sum(len(texts[ref]) for ref in refs)
        group.append(row)
        used |= refs
        size += characters + added
    if group:
        yield group


def claim_packet(group, texts, request, calculation_ids):
    authorized = {ref for row in group for ref in row["authorized"]}
    vocabulary = set(_content_tokens(" ".join(row["text"] for row in group)))
    previews = {}
    def overlap(excerpt):
        return len(vocabulary.intersection(_content_tokens(excerpt)))

    for ref, text in texts.items():
        if ref in authorized or ref in calculation_ids:
            continue
        excerpts = [text[start:start + 340] for start in range(0, len(text), 260)]
        if excerpts:
            excerpt = max(excerpts, key=overlap)
            if score := overlap(excerpt):
                previews[ref] = (score, excerpt)
    ranked = sorted(previews, key=lambda ref: (-previews[ref][0], ref))[:5]
    return {
        "question": request["question"],
        "claims": group,
        "authorized_excerpts": {ref: texts[ref] for ref in sorted(authorized - calculation_ids)},
        "checked_arithmetic": {ref: texts[ref] for ref in sorted(authorized & calculation_ids)},
        "uncited_search_index": {ref: previews[ref][1] for ref in ranked},
    }


def assessment_schema(group, packet, *, challenge):
    statuses = CHALLENGE if challenge else SUPPORT
    rows = {}
    for row in group:
        allowed = row["authorized"]
        columns = {
            "status": choices(*statuses),
            "evidence_ids": seq(choices(*allowed) if allowed else ID, 0, min(4, len(allowed))),
            "reason": TEXT,
        }
        if challenge:
            index = sorted((packet["uncited_search_index"].keys() |
                            packet["authorized_excerpts"].keys()) - set(allowed))
            columns["gap_ids"] = seq(choices(*index) if index else ID, 0, min(2, len(index)))
        rows[row["id"]] = obj(**columns)
    return obj(**rows)


def decision_for(row, support, challenge):
    """Resolve the two judgments without a third semantic call."""
    if challenge["status"] in {"contradiction", "counterexample", "missing_premise"}:
        return "reject", challenge["reason"]
    if support["status"] == "unsupported":
        return "reject", support["reason"]
    if support["status"] == "non_claim" and row["kind"] == "fact":
        return "withhold", "A declared fact could not be assessed as a claim."
    if "uncertain" in (support["status"], challenge["status"]):
        return "withhold", "At least one independent assessment could not settle this claim."
    return "accept", support["reason"]


def review_dual(out, call, request, pack, brief, label, budget):
    content = brief["content"]
    texts = _span_texts(pack)
    findings, errors, uncertain, facts, prose, witness_rows = [], [], [], {}, [], []
    skills = {name: _synth() / f"dual-{name}.md" for name in ("support", "challenge")}
    try:
        brief_graph(brief)
        derivations = {}
        for entry in content.get("derivations", ()):
            check_equation(entry["expression"], entry["result"], allow_powers=True)
            derivations[entry["id"]] = set(entry["operands"])
            texts[entry["id"]] = f'{entry["expression"]}; recomputed result: {entry["result"]}'

        def row(loc, text, allowed, kind, case=None):
            refs = set(allowed).intersection(texts)
            refs.update(ref for ref, operands in derivations.items() if operands and operands <= refs)
            claim = {"id": loc, "kind": kind, "text": text, "authorized": sorted(refs)}
            if case:
                claim["case"] = case
            return claim

        fact_origins = {fact["id"]: fact["evidence_ids"] for fact in content["facts"]}
        rows = [row(f"facts/{fact['id']}", fact["proposition"], fact["evidence_ids"], "fact")
                for fact in content["facts"]]
        example = content.get("example") or {}
        example_case = {k: example[k] for k in ("scenario", "assumptions") if example.get(k)}
        transfer = content.get("transfer") or {}
        for section in sections_for(brief):
            loc = section["location"]
            allowed = set(section["origin_ids"])
            for fact_id in section["fact_ids"]:
                allowed.update(fact_origins[fact_id])
            case = (example_case if loc in {"example/result", "example/limits"} else
                    {"question": transfer["question"]} if loc in {"transfer/answer", "transfer/reasoning"} else None)
            rows.extend(row(f"{loc}[{i}]", text, allowed, "prose", case)
                        for i, text in enumerate(section["sentences"]))

        for index, group in enumerate(claim_groups(rows, texts, budget)):
            packet = claim_packet(group, texts, request, derivations.keys())
            judgments = {}
            for name, skill in skills.items():
                schema = assessment_schema(group, packet, challenge=name == "challenge")
                try:
                    judgments[name] = call(f"dual-{label}-{index:02}-{name}", skill, packet, schema, 2100)
                except (ModelOutputLimit, ModelResponseError) as error:
                    errors.append({"kind": "response_contract", "location": f"{index:02}-{name}",
                                   "observation": str(error)})
            for item in group:
                loc = item["id"]
                record = {name: result[loc] for name, result in judgments.items()}
                if len(record) == 2:
                    support, challenge = record["support"], record["challenge"]
                    if support["status"] == "supported" and not support["evidence_ids"]:
                        errors.append({"kind": "response_contract", "location": loc,
                                       "observation": "Support needs authorized evidence."})
                    elif challenge["gap_ids"] and challenge["status"] != "missing_premise":
                        errors.append({"kind": "response_contract", "location": loc,
                                       "observation": "A citation gap must identify a missing premise."})
                    else:
                        decision, reason = decision_for(item, support, challenge)
                        record["decision"] = decision
                        if decision == "reject":
                            refs = challenge["gap_ids"] + challenge["evidence_ids"] + support["evidence_ids"]
                            _add(findings, "missing_evidence" if challenge["gap_ids"] else "fidelity",
                                 loc, reason, "Supply the missing support or qualify the claim.", refs)
                        elif decision == "withhold":
                            uncertain.append(loc)
                if item["kind"] == "fact":
                    facts[loc] = record
                else:
                    prose.append({"sections": [loc.split("[")[0]], "result": {loc: record}})
                for stage, assessment in judgments.items():
                    for ref in assessment[loc]["evidence_ids"]:
                        witness_rows.append({"location": loc, "stage": stage, "span": ref,
                                             "start": 0, "end": len(texts[ref]), "quote": texts[ref]})
    except (ValueError, RuntimeError, OSError, ArithmeticError) as error:
        errors.append({"kind": "reviewer_error", "location": label, "observation": str(error)})

    decision = "reviewer_error" if errors else "reject" if findings else "withhold" if uncertain else "accept"
    receipt = {
        "schema_version": "DualBriefReview/1", "brief_sha256": digest(brief), "status": decision,
        "decision": decision, "model": call.identity, "facts": facts, "prose": prose,
        "facts_sha256": digest(facts), "prose_sha256": digest(prose),
        "findings": findings, "errors": errors, "uncertain": uncertain, "resolved_witnesses": witness_rows,
        "skills": {name: {"path": f"skills/synthesize/{skill.name}",
                          "sha256": _skill_sha(f"skills/synthesize/{skill.name}")}
                   for name, skill in skills.items()},
    }
    save(out / f"review-v8-{label}.json", receipt)
    return receipt
