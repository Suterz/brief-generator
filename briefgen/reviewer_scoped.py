"""Opt-in bundle reviewer with source IDs and independent inference checks."""
import ast

from .arithmetic import search_dependency
from .contracts import ID, TEXT, check_equation, choices, digest, obj, save, seq
from .evidence_refs import resolve_quote
from .runtime import ModelOutputLimit, ModelResponseError


SKILL = "skills/synthesize/scoped-audit.md"
COMPARISON = obj(left=TEXT, operator=choices("=", "!=", "<", "<=", ">", ">="), right=TEXT)
VARIABLE = obj(name=TEXT, meaning=TEXT)
LAW = obj(expression=TEXT, source_id=ID, variables=seq(VARIABLE, 1, 8),
          assumptions=seq(COMPARISON, 0, 8))
PREDICTOR = obj(predictor=TEXT, relation=choices("determined_by", "strictly_increases", "strictly_decreases"),
                assumptions=seq(COMPARISON, 0, 8))
FIXED = obj(fixed=seq(obj(variable=TEXT, quote=TEXT), 0, 8))
ALTERNATIVE = obj(alternative={"anyOf": [
    obj(changed_input=TEXT, matching_case=TEXT, case=TEXT), {"type": "null"},
]})


def alternatives(call, prefix, skill, row, evidence, setup):
    packet = {"target": row["text"], "evidence": evidence, "setup": setup}
    try:
        proposal = call(f"{prefix}-alternative", skill("alternative"), packet, ALTERNATIVE, 950)
    except ModelOutputLimit:
        proposal = call(f"{prefix}-alternative-budget", skill("alternative"), packet, ALTERNATIVE, 1600)
    alternative = proposal["alternative"]
    if alternative is None:
        return "no_counterexample", proposal
    changed_case = {key: alternative[key] for key in ("changed_input", "case")}
    admitted = call(f"{prefix}-admission", skill("admission"), {"setup": setup, **changed_case},
                    obj(status=choices("admitted", "excluded", "uncertain"), reason=TEXT), 500)
    if admitted["status"] == "excluded":
        return "alternative_excluded", {**proposal, "admission": admitted}
    effect = call(f"{prefix}-effect", skill("effect"),
                  {"target": row["text"], "evidence": evidence, **changed_case},
                  obj(rule=choices("obeys", "violates", "uncertain"),
                      scope=choices("within", "outside", "uncertain"),
                      outcome=choices("conflicts", "agrees", "uncertain"), reason=TEXT), 600)
    result = (admitted["status"], effect["rule"], effect["scope"], effect["outcome"])
    detail = {**proposal, "admission": admitted, "effect": effect}
    if "uncertain" in result:
        return "uncertain", detail
    return ("counterexample" if result == ("admitted", "obeys", "within", "conflicts")
            else "no_counterexample"), detail


def formal_call(call, name, skill, packet, key, shape, expression):
    schema = obj(**{key: {"anyOf": [shape, {"type": "null"}]}})
    for attempt in range(2):
        value = call(name if not attempt else f"{name}-contract", skill, packet, schema, 850)[key]
        if value is None:
            return None
        expressions = [value[expression], *(comparison[side] for comparison in value["assumptions"]
                                            for side in ("left", "right"))]
        try:
            for term in expressions:
                ast.parse(term.strip().replace("^", "**"), mode="eval")
        except SyntaxError:
            packet = {**packet, "contract_correction": {"error": "Only arithmetic in expressions "
                      "and comparisons. Prose definitions belong in variables.", "previous": value}}
            continue
        return value
    raise ValueError(f"{name}: formalization still has a non-arithmetic expression")


def dependencies(call, prefix, skill, row, evidence, setup):
    source = formal_call(call, f"{prefix}-law", skill("source-law"), {"evidence": evidence},
                         "law", LAW, "expression")
    if not source:
        return "not_formalized", None
    if source["source_id"] not in evidence:
        raise ValueError("law cites a source that is not authorized for this item")
    scope = call(f"{prefix}-explicit-fixed", skill("explicit-fixed"),
                 {"target": row["text"], "setup": setup, "variables": source["variables"]}, FIXED, 550)
    fixed = explicit_fixed(scope["fixed"], row["text"], setup, source["variables"])
    packet = {"target": row["text"], "variables": source["variables"]}
    for attempt in range(2):
        suffix = "-scope" if attempt else ""
        target = formal_call(call, f"{prefix}-predictor{suffix}", skill("predictor"),
                             packet, "predictor", PREDICTOR, "predictor")
        detail = {"law": source, "predictor": target, "explicit_fixed": scope["fixed"]}
        if not target:
            return ("uncertain" if attempt else "not_formalized"), detail
        witness = search_dependency(source["expression"], target["predictor"], target["relation"],
                                    fixed=fixed, assumptions=[*source["assumptions"], *target["assumptions"]])
        detail["witness"] = witness
        attested = call(f"{prefix}-mapping{suffix}", skill("mapping-check"),
                       {"target": row["text"], "setup": setup, "evidence": evidence, **detail},
                       obj(status=choices("applies", "does_not_apply", "uncertain"), reason=TEXT), 700)
        detail["mapping_check"] = attested
        if attested["status"] == "applies":
            return ("counterexample" if witness else "no_witness_in_grid"), detail
        if attested["status"] == "uncertain":
            return "uncertain", detail
        packet = {**packet, "rejected_mapping": target, "scope_objection": attested["reason"]}
    return "uncertain", detail


def explicit_fixed(references, target, setup, variables):
    names = {entry["name"] for entry in variables}
    texts = [target, *setup.values()]
    result = []
    for ref in references:
        if ref["variable"] not in names or not any(resolve_quote(text, ref["quote"]) for text in texts):
            raise ValueError("fixed input requires an exact quotation from the target or its setup")
        if ref["variable"] in result:
            raise ValueError("fixed input was specified twice")
        result.append(ref["variable"])
    return result


def row_contract(row, assessment, texts):
    evidence, gaps = assessment["evidence_ids"], assessment["gap_ids"]
    if len(set(evidence)) != len(evidence) or not set(evidence) <= set(row["allowed"]):
        return "support IDs must be distinct and authorized for this item"
    if not set(gaps) <= texts.keys() - set(row["allowed"]):
        return "citation gaps must identify uncited retrieved spans"
    if assessment["status"] == "supported" and (not evidence or gaps):
        return "supported material claims need authorized evidence and no citation gap"
    if assessment["status"] == "source_limit" and (gaps or assessment["challenge"] != "none"):
        return "a limitation of the supplied sources cannot carry an inference challenge or a gap"
    return None


def audit_group(call, name, skill, rows, texts, context, setup=()):
    usable = {key for row in rows for key in row["allowed"]}
    packet = {"items": rows, "context": context, "evidence": {key: texts[key] for key in sorted(usable)},
              "case_setup": dict(setup),
              "other_sources": {key: texts[key][:240] for key in sorted(texts.keys() - usable)}}
    schema = obj(**{
        row["id"]: obj(status=choices("supported", "requires_premise", "contradicted",
                                    "uncertain", "non_claim", "source_limit"),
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
    fact_records, prose_records, verified_facts = {}, [], {}
    names = ("audit", "source-law", "predictor", "explicit-fixed", "mapping-check",
             "alternative", "admission", "effect")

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
        evidence = {ref: texts[ref] for ref in item["allowed"] if ref not in verified_facts}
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
        elif outcome == "uncertain" or (outcome == "not_formalized" and "proportional" in item["text"].lower()):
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
                if result[item["id"]]["status"] in {"non_claim", "source_limit"}:
                    raise ValueError(f"{item['id']}: a declared fact cannot be treated as non-claim")
                consider(item, result[item["id"]])
        unverified = set(uncertain) | {finding["location"] for finding in findings}
        for fact in fact_rows:
            key = fact["id"]
            assessment = fact_records[key]
            if assessment["status"] == "supported" and key not in unverified:
                ref = f"verified-{key.split('/')[-1]}"
                verified_facts[ref] = assessment["evidence_ids"]
                scope = facts[key.split("/")[-1]].get("scope")
                texts[ref] = fact["text"] + (f" Scope: {scope}" if scope else "")
        context["verified_fact_ids"] = sorted(verified_facts)
        for section in sections_for(brief):
            allowed = set(section["origin_ids"]) | verified_facts.keys()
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
        {"location": loc, "span": key, "start": 0, "end": len(texts[key]), "quote": texts[key],
         **({"role": "verified_fact", "evidence_ids": verified_facts[key]} if key in verified_facts else {})}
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
