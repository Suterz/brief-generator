"""Two independent semantic decisions on the same bounded claim packet."""
from .contracts import ID, TEXT, check_equation, choices, digest, obj, save, seq
from .evidence_refs import resolve_quote
from .reviewer_scoped import brief_graph
from .reviewer_v8 import _add, _content_tokens, _skill_sha, _span_texts, _synth, sections_for
from .runtime import ModelOutputLimit, ModelResponseError


SUPPORT = ("supported", "unsupported", "uncertain", "non_claim")
CHALLENGE = ("clear", "missing_premise", "contradiction", "counterexample", "uncertain")
MATERIAL = {"missing_premise", "contradiction", "counterexample"}


def claim_groups(rows, texts, budget, *, educational=False):
    if educational:
        buckets = {}
        for row in rows:
            key = (row["kind"], bool(row.get("case")), tuple(row["authorized"]))
            buckets.setdefault(key, []).append(row)
        for bucket in buckets.values():
            yield from claim_groups(bucket, texts, budget)
        return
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


def assessment_schema(group, packet, *, challenge, educational=False):
    statuses = CHALLENGE if challenge else SUPPORT
    if educational:
        statuses += ("minor", "citation_gap")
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
            columns["gap_ids"] = seq(choices(*index) if index else ID, 0, min(1 if educational else 2, len(index)))
            if educational:
                columns["gap_quote"] = {"type": "string", "maxLength": 340}
                if row["id"].startswith("example/result["):
                    columns["variation_check"] = {"type": "string", "minLength": 1, "maxLength": 320}
        if educational:
            columns["correction"] = {"type": "string", "maxLength": 360}
        rows[row["id"]] = obj(**columns)
    return obj(**rows)


def decision_for(row, support, challenge):
    """Resolve the two judgments without a third semantic call."""
    if challenge["status"] in MATERIAL:
        return "reject", challenge["reason"]
    if challenge["status"] == "citation_gap":
        if support["status"] == "unsupported":
            return "withhold", "The support call found a material objection beyond citation bookkeeping."
        return "repair", challenge["reason"]
    if support["status"] == "unsupported":
        return "reject", support["reason"]
    if support["status"] == "non_claim" and row["kind"] == "fact":
        return "withhold", "A declared fact could not be assessed as a claim."
    if support["status"] in {"uncertain", "citation_gap"} or challenge["status"] == "uncertain":
        return "withhold", "At least one independent assessment could not settle this claim."
    return "accept", support["reason"]


def prerequisite_sources(content, fact_origins):
    """Resolve citations through explicit earlier outline links, never from neighboring rows."""
    outline = [("intro", "introduction", content["introduction"])]
    outline.extend((f"step-{i + 1}", f"steps/{i}", item) for i, item in enumerate(content["steps"]))
    outline.append(("conclusion", "conclusion", content["conclusion"]))
    closures, inherited = {}, {}
    for step, location, item in outline:
        ancestors = set().union(*(closures[parent] for parent in item.get("requires", ())))
        inherited[location] = ancestors
        closures[step] = ancestors.union(*(fact_origins[fact] for fact in item["fact_ids"]))
    return inherited


def claim_rows(pack, brief, *, educational):
    content = brief["content"]
    texts = _span_texts(pack)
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
    prerequisites = prerequisite_sources(content, fact_origins) if educational else {}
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
        inherited = prerequisites.get(loc, set()) - allowed
        for i, text in enumerate(section["sentences"]):
            item = row(f"{loc}[{i}]", text, allowed | inherited, "prose", case)
            if inherited:
                item["prerequisite_evidence_ids"] = sorted(inherited.intersection(item["authorized"]))
            rows.append(item)
    return rows, texts, set(derivations)


def review_dual(out, call, request, pack, brief, label, budget, *, educational=False):
    findings, errors, uncertain, facts, prose, witness_rows = [], [], [], {}, [], []
    profile = "educational" if educational else "dual"
    skills = {name: _synth() / f"{profile}-{name}.md" for name in ("support", "challenge")}
    try:
        rows, texts, calculation_ids = claim_rows(pack, brief, educational=educational)

        for index, group in enumerate(claim_groups(rows, texts, budget, educational=educational)):
            packet = claim_packet(group, texts, request, calculation_ids)
            if educational:
                packet["audience"] = request.get("audience", "")
            judgments = {}
            for name, skill in skills.items():
                schema = assessment_schema(group, packet, challenge=name == "challenge",
                                           educational=educational)
                try:
                    judgments[name] = call(f"{profile}-{label}-{index:02}-{name}", skill, packet, schema,
                                           2800 if educational else 2100)
                except (ModelOutputLimit, ModelResponseError) as error:
                    errors.append({"kind": "response_contract", "location": f"{index:02}-{name}",
                                   "observation": str(error)})
            for item in group:
                loc = item["id"]
                record = {name: result[loc] for name, result in judgments.items()}
                if len(record) == 2:
                    support, challenge = record["support"], record["challenge"]
                    if support["status"] in {"supported", "minor"} and not support["evidence_ids"]:
                        errors.append({"kind": "response_contract", "location": loc,
                                       "observation": "Support needs authorized evidence."})
                    elif challenge["gap_ids"] and challenge["status"] != (
                            "citation_gap" if educational else "missing_premise"):
                        errors.append({"kind": "response_contract", "location": loc,
                                       "observation": "Gap references are inconsistent with the challenge status."})
                    else:
                        decision, reason = decision_for(item, support, challenge)
                        if educational and challenge["status"] == "citation_gap":
                            gap = next(iter(challenge["gap_ids"]), None)
                            excerpt = (packet["uncited_search_index"].get(gap)
                                       or packet["authorized_excerpts"].get(gap, ""))
                            offsets = (resolve_quote(texts[gap], challenge["gap_quote"])
                                       if gap and resolve_quote(excerpt, challenge["gap_quote"]) else None)
                            if offsets is None:
                                decision = "withhold"
                                reason = "The proposed citation does not have an exact witness in collected evidence."
                        record["decision"] = decision
                        if decision in {"reject", "repair"}:
                            refs = challenge["gap_ids"] + challenge["evidence_ids"] + support["evidence_ids"]
                            origin = challenge if challenge["status"] in MATERIAL | {"citation_gap"} else support
                            correction = (origin["correction"].strip() if educational else
                                          "Supply the missing support or qualify the claim.")
                            if not correction:
                                errors.append({"kind": "response_contract", "location": loc,
                                               "observation": "A finding needs a targeted correction."})
                            else:
                                kind = ("citation_gap" if decision == "repair" else
                                        "missing_evidence" if challenge["gap_ids"] else "fidelity")
                                _add(findings, kind, loc, reason, correction, refs)
                                if educational:
                                    findings[-1].update(exact_text=item["text"], materiality=(
                                        "citation_only" if decision == "repair" else "material"))
                                    if decision == "repair":
                                        start, end = offsets
                                        findings[-1].update(citation_id=gap, citation_quote=texts[gap][start:end],
                                                            citation_start=start, citation_end=end)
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

    material = any(finding["kind"] != "citation_gap" for finding in findings)
    decision = ("reviewer_error" if errors else "reject" if material else "withhold" if uncertain else
                "repair" if findings else "accept")
    receipt = {
        "schema_version": "EducationalBriefReview/1" if educational else "DualBriefReview/1",
        "brief_sha256": digest(brief), "status": decision,
        "decision": decision, "model": call.identity, "facts": facts, "prose": prose,
        "facts_sha256": digest(facts), "prose_sha256": digest(prose),
        "findings": findings, "errors": errors, "uncertain": uncertain, "resolved_witnesses": witness_rows,
        "skills": {name: {"path": f"skills/synthesize/{skill.name}",
                          "sha256": _skill_sha(f"skills/synthesize/{skill.name}")}
                   for name, skill in skills.items()},
    }
    save(out / f"review-v8-{label}.json", receipt)
    return receipt
