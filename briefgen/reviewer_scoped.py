"""Opt-in bundle reviewer with source IDs and independent inference checks."""
from .arithmetic import search_dependency
from .contracts import ID, TEXT, check_equation, choices, digest, obj, save, seq
from .runtime import ModelResponseError


SKILL = "skills/synthesize/scoped-audit.md"
COMPARISON = obj(left=TEXT, operator=choices("=", "!=", "<", "<=", ">", ">="), right=TEXT)
VARIABLE = obj(name=TEXT, meaning=TEXT)
LAW = obj(expression=TEXT, source_id=ID, variables=seq(VARIABLE, 1, 8),
          assumptions=seq(COMPARISON, 0, 8))
PREDICTOR = obj(predictor=TEXT, relation=choices("determined_by", "strictly_increases", "strictly_decreases"),
                fixed=seq(TEXT, 0, 8), assumptions=seq(COMPARISON, 0, 8))


def alternatives(call, prefix, skill, row, evidence, setup):
    proposal = call(f"{prefix}-alternative", skill("alternative"),
                    {"target": row["text"], "evidence": evidence, "setup": setup},
                    obj(alternative={"anyOf": [obj(changed_input=TEXT, case=TEXT), {"type": "null"}]}), 750)
    alternative = proposal["alternative"]
    if alternative is None:
        return "no_counterexample", proposal
    admitted = call(f"{prefix}-admission", skill("admission"), {"setup": setup, **alternative},
                    obj(status=choices("admitted", "excluded", "uncertain"), reason=TEXT), 500)
    if admitted["status"] == "excluded":
        return "alternative_excluded", {**proposal, "admission": admitted}
    effect = call(f"{prefix}-effect", skill("effect"),
                  {"target": row["text"], "evidence": evidence, **alternative},
                  obj(rule=choices("obeys", "violates", "uncertain"),
                      scope=choices("within", "outside", "uncertain"),
                      outcome=choices("conflicts", "agrees", "uncertain"), reason=TEXT), 600)
    result = (admitted["status"], effect["rule"], effect["scope"], effect["outcome"])
    detail = {**proposal, "admission": admitted, "effect": effect}
    if "uncertain" in result:
        return "uncertain", detail
    return ("counterexample" if result == ("admitted", "obeys", "within", "conflicts")
            else "no_counterexample"), detail


def dependencies(call, prefix, skill, row, evidence, setup):
    source = call(f"{prefix}-law", skill("source-law"), {"evidence": evidence},
                  obj(law={"anyOf": [LAW, {"type": "null"}]}), 850)["law"]
    if not source:
        return "not_formalized", None
    if source["source_id"] not in evidence:
        raise ValueError("law cites a source that is not authorized for this item")
    target = call(f"{prefix}-predictor", skill("predictor"),
                  {"target": row["text"], "variables": source["variables"]},
                  obj(predictor={"anyOf": [PREDICTOR, {"type": "null"}]}), 850)["predictor"]
    detail = {"law": source, "predictor": target}
    if not target:
        return "not_formalized", detail
    witness = search_dependency(source["expression"], target["predictor"], target["relation"],
                                fixed=target["fixed"], assumptions=[*source["assumptions"], *target["assumptions"]])
    detail["witness"] = witness
    if not witness:
        return "no_witness_in_grid", detail
    attested = call(f"{prefix}-mapping", skill("mapping-check"),
                   {"target": row["text"], "setup": setup, "evidence": evidence, **detail},
                   obj(status=choices("applies", "does_not_apply", "uncertain"), reason=TEXT), 700)
    detail["mapping_check"] = attested
    return {"applies": "counterexample", "uncertain": "uncertain",
            "does_not_apply": "mapping_rejected"}[attested["status"]], detail


def row_contract(row, assessment, texts):
    evidence, gaps = assessment["evidence_ids"], assessment["gap_ids"]
    if len(set(evidence)) != len(evidence) or not set(evidence) <= set(row["allowed"]):
        return "support IDs must be distinct and authorized for this item"
    if not set(gaps) <= texts.keys() - set(row["allowed"]):
        return "citation gaps must identify uncited retrieved spans"
    if assessment["status"] == "supported" and (not evidence or gaps):
        return "supported material claims need authorized evidence and no citation gap"
    return None


def audit_group(call, name, skill, rows, texts, context, setup=()):
    usable = {key for row in rows for key in row["allowed"]}
    packet = {"items": rows, "context": context, "evidence": {key: texts[key] for key in sorted(usable)},
              "case_setup": dict(setup),
              "other_sources": {key: texts[key][:240] for key in sorted(texts.keys() - usable)}}
    schema = obj(**{
        row["id"]: obj(status=choices("supported", "requires_premise", "contradicted", "uncertain", "non_claim"),
                       evidence_ids=seq(choices(*row["allowed"]) if row["allowed"] else ID,
                                        0, min(8, len(row["allowed"]))),
                       gap_ids=seq(ID, 0, 4), challenge=choices("none", "dependency", "worked_result"),
                       reason=TEXT) for row in rows
    })
    for attempt in range(2):
        try:
            result = call(name if not attempt else f"{name}-contract", skill("audit"), packet, schema, 1800)
            errors = {row["id"]: error for row in rows
                      if (error := row_contract(row, result[row["id"]], texts))}
            if not errors:
                return result
            correction = {"errors": errors, "previous_response": result}
        except ModelResponseError as error:
            correction = {"error": str(error), "saved_raw_response": error.raw_path.name}
        packet = {**packet, "contract_correction": correction}
    raise ValueError(f"scoped audit contract failed: {correction}")


def review_scoped(out, call, request, pack, brief, label):
    from .reviewer_v8 import _add, _skill_sha, _synth, _span_texts, sections_for

    content = brief["content"]
    facts = {fact["id"]: fact for fact in content["facts"]}
    texts = _span_texts(pack)
    findings, errors, challenges, uncertain = [], [], [], []
    fact_records, prose_records = {}, []
    names = ("audit", "source-law", "predictor", "mapping-check", "alternative", "admission", "effect")

    def skill(name):
        return _synth() / f"scoped-{name}.md"

    def row(key, text, allowed):
        return {"id": key, "text": text, "allowed": sorted(set(allowed) & texts.keys())}

    def consider(item, result, *, worked=False):
        key = item["id"]
        status = result["status"]
        if status == "uncertain":
            uncertain.append(key)
        elif status in {"requires_premise", "contradicted"}:
            _add(findings, "missing_evidence" if result["gap_ids"] else "fidelity",
                 key, result["reason"], "Supply the missing support or qualify the claim.", result["gap_ids"])
        if status != "supported":
            return
        evidence = {ref: texts[ref] for ref in item["allowed"]}
        prefix = f"scoped-{label}-{slug(key)}"
        if result["challenge"] == "dependency" or "proportional" in item["text"].lower():
            outcome, trace = dependencies(call, prefix, skill, item, evidence, setup if worked else {})
        elif worked:
            outcome, trace = alternatives(call, prefix, skill, item, evidence, setup)
        else:
            return
        challenges.append({"location": key, "status": outcome, "trace": trace})
        if outcome == "counterexample":
            explanation = trace.get("mapping_check", trace.get("effect", {})).get("reason", "")
            _add(findings, "missing_step", key, explanation,
                 "State the needed condition or revise the conclusion.", result["evidence_ids"])
        elif outcome in {"uncertain", "not_formalized"}:
            uncertain.append(key)

    def slug(key):
        return key.replace("/", "-").replace("[", "-").replace("]", "")

    setup = {key: value for key, value in (content.get("example") or {}).items()
             if key in {"scenario", "assumptions"}}
    context = {"question": request["question"], "audience": request["audience"]}
    try:
        verified_calculations = []
        for derivation in content.get("derivations", []):
            expression, result = derivation["expression"], derivation["result"]
            check_equation(expression, result, allow_powers=True)
            verified_calculations.append(derivation["id"])
            texts[derivation["id"]] = f"{expression}; verified result: {result}"
        context["verified_calculations"] = verified_calculations
        fact_rows = [row(f"facts/{key}", val["proposition"], val["evidence_ids"]) for key, val in facts.items()]
        for start in range(0, len(fact_rows), 4):
            group = fact_rows[start:start + 4]
            result = audit_group(call, f"scoped-{label}-facts-{start:02}", skill, group, texts, context)
            fact_records.update(result)
            for item in group:
                if result[item["id"]]["status"] == "non_claim":
                    raise ValueError(f"{item['id']}: a declared fact cannot be treated as non-claim")
                consider(item, result[item["id"]])
        for section in sections_for(brief):
            allowed = set(section["origin_ids"])
            for key in section["fact_ids"]:
                allowed.update(facts[key]["evidence_ids"])
            loc = section["location"]
            worked = loc.startswith("example/")
            items = [row(f"{loc}[{i}]", sentence, allowed) for i, sentence in enumerate(section["sentences"])]
            for start in range(0, len(items), 4):
                group = items[start:start + 4]
                result = audit_group(call, f"scoped-{label}-{slug(loc)}-{start:02}", skill, group, texts,
                                     context, setup if worked else {})
                prose_records.append({"sections": [loc], "result": result})
                for item in group:
                    consider(item, result[item["id"]], worked=loc == "example/result")
    except (ValueError, RuntimeError, OSError, ArithmeticError) as error:
        errors.append({"kind": "reviewer_error", "observation": str(error), "location": label})

    decision = ("reviewer_error" if errors else "reject" if findings else "withhold" if uncertain else "accept")
    witnesses = [
        {"location": loc, "span": key, "start": 0, "end": len(texts[key]), "quote": texts[key]}
        for group in [fact_records, *(record["result"] for record in prose_records)]
        for loc, result in group.items() for key in result["evidence_ids"]
    ]
    record = {"schema_version": "ReviewerScoped/1", "decision": decision, "status": decision,
              "brief_sha256": digest(brief), "facts_sha256": digest(fact_records),
              "prose_sha256": digest(prose_records), "facts": fact_records, "prose": prose_records,
              "findings": findings, "errors": errors, "uncertain": uncertain, "challenges": challenges,
              "resolved_witnesses": witnesses,
              "model": call.identity,
              "skills": {name: {"path": str(skill(name).relative_to(_synth().parent.parent)),
                                "sha256": _skill_sha(str(skill(name).relative_to(_synth().parent.parent)))}
                         for name in names}}
    save(out / f"review-v8-{label}.json", record)
    return record
