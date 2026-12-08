"""Opt-in bundle reviewer with source IDs and independent inference checks."""
import ast
import re

from .arithmetic import search_dependency
from .contracts import ID, TEXT, check_equation, choices, digest, obj, save, seq
from .evidence_refs import resolve_quote
from .proof_refs import validate_dependencies
from .runtime import ModelOutputLimit, ModelResponseError


SKILL = "skills/synthesize/scoped-audit.md"
ASSUMPTION = obj(left=TEXT, operator=choices("=", "!=", "<", "<=", ">", ">="), right=TEXT,
                 role=choices("source_condition", "hypothetical", "definition",
                              "physical_constraint", "verified_intermediate", "unestablished"),
                 quote=TEXT)
VARIABLE = obj(name=TEXT, meaning=TEXT)
LAW = obj(expression=TEXT, source_id=ID, variables=seq(VARIABLE, 1, 8),
          assumptions=seq(ASSUMPTION, 0, 8))
PREDICTOR = obj(predictor=TEXT, relation=choices("determined_by", "strictly_increases", "strictly_decreases"),
                assumptions=seq(ASSUMPTION, 0, 8))
FIXED = obj(fixed=seq(obj(variable=TEXT, quote=TEXT), 0, 8))
ANCHOR = obj(variable=TEXT, quote=TEXT)
SCOPE = obj(scope=choices("within", "outside", "uncertain"),
            basis=choices("fixed", "free", "unstated"), anchors=seq(ANCHOR, 0, 4), reason=TEXT)
ALTERNATIVE = obj(alternative={"anyOf": [
    obj(changed_variable=TEXT, changed_input=TEXT, matching_case=TEXT, case=TEXT),
    {"type": "null"},
]})
INTEGRITY = obj(status=choices("supported", "requires_premise", "uncertain"),
                evidence_ids=seq(ID, 0, 4), reason=TEXT)
NUMERIC = re.compile(r"(?:\d\s*(?:/|out of|of)\s*\d|\d\s*(?:%|percent))", re.I)
GROUP = re.compile(r"\b(?:seals?|subjects?|participants?|students?|patients?|animals?|people|"
                   r"persons?|individuals?|they|them|their|all|each|every|most|many|several|groups?)\b", re.I)
ORDER = re.compile(r"\b(?:first|next|finally|followed by|successive|"
                   r"subsequently|sequence|order(?!\s+to))\b", re.I)
STOP = set("""a an the and or but nor so of to in on at by for with from into onto over under
about as is are was were be been being it its this that these those their there they them
we our you your he she his her i not no than then when while which who whom whose what
can could may might must shall should will would do does did have has had also such very
more most less least other another same each any all both either neither only just even
because if unless until since although though whereas therefore thus hence""".split())


def _tokens(text):
    return {token for token in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(token) >= 4 and token not in STOP}


def _shares(left, right):
    return bool(_tokens(left) & _tokens(right))


def _proposal(call, prefix, skill, row, evidence, setup, previous=None):
    packet = {"target": row["text"], "evidence": evidence, "setup": setup}
    if previous is not None:
        packet["previous_rejected_case"] = previous
    try:
        proposal = call(f"{prefix}-alternative", skill("alternative"), packet, ALTERNATIVE, 950)
    except ModelOutputLimit:
        proposal = call(f"{prefix}-alternative-budget", skill("alternative"), packet, ALTERNATIVE, 1600)
    return proposal


def _scope(call, prefix, skill, row, changed_case, setup):
    packet = {"target": row["text"], "setup": setup, **changed_case}
    result = None
    for attempt in range(2):
        result = call(f"{prefix}-case-scope" if not attempt else f"{prefix}-case-scope-contract",
                      skill("case-scope"), packet, SCOPE, 650)
        if result["scope"] != "outside":
            return result
        if result["basis"] == "fixed":
            anchors = []
            for anchor in result["anchors"]:
                quote = anchor["quote"].strip()
                if (not quote or not anchor["variable"].strip()
                        or not _shares(anchor["variable"], changed_case["changed_variable"])
                        or not _shares(quote, anchor["variable"])
                        or not any(resolve_quote(text, quote) for text in (row["text"], *setup.values()))):
                    continue
                anchors.append(anchor)
            if anchors:
                result["anchors"] = anchors
                return result
        correction = {
            "error": "An outside verdict requires basis=fixed, an anchor variable matching the changed "
                     "variable, and an exact contiguous quotation in the target or setup that states the "
                     "restriction. Illustrative, unspecified, free or unstated values are not fixed. If the "
                     "changed input is not expressly fixed, return within.",
            "previous": result,
        }
        packet = {**packet, "contract_correction": correction}
    return {"scope": "uncertain", "basis": "unstated", "anchors": [],
            "reason": (result or {}).get("reason", "") +
            " [An outside verdict lacked a valid textual fixed-input anchor; withheld.]"}


def _one_alternative(call, prefix, skill, row, evidence, setup, previous=None):
    proposal = _proposal(call, prefix, skill, row, evidence, setup, previous)
    alternative = proposal["alternative"]
    if alternative is None:
        return "no_counterexample", proposal
    changed_case = {key: alternative[key] for key in ("changed_variable", "changed_input", "case")}
    admitted = call(f"{prefix}-admission", skill("admission"),
                    {"setup": setup, "changed_variable": alternative["changed_variable"],
                     "changed_input": alternative["changed_input"], "case": alternative["case"]},
                    obj(status=choices("admitted", "excluded", "uncertain"), reason=TEXT), 500)
    detail = {**proposal, "admission": admitted}
    if admitted["status"] == "excluded":
        return "alternative_excluded", detail
    effect = call(f"{prefix}-effect", skill("effect"),
                  {"evidence": evidence, "changed_variable": alternative["changed_variable"],
                   "changed_input": alternative["changed_input"], "case": alternative["case"]},
                  obj(rule=choices("obeys", "violates", "uncertain"), reason=TEXT), 600)
    detail["effect"] = effect
    if effect["rule"] == "violates":
        return "no_counterexample", detail
    scope = _scope(call, prefix, skill, row, changed_case, setup)
    detail["case_scope"] = scope
    if scope["scope"] == "outside":
        return "no_counterexample", detail
    comparison = call(f"{prefix}-outcome", skill("outcome-comparison"),
                      {"target": row["text"], "hypothetical_result": alternative["case"]},
                      obj(outcome=choices("conflicts", "agrees", "uncertain"), reason=TEXT), 450)
    detail["outcome_comparison"] = comparison
    if scope["scope"] == "uncertain":
        if (comparison["outcome"] == "conflicts" and admitted["status"] == "admitted"
                and effect["rule"] == "obeys"):
            return "unresolved_scope", detail
        return "uncertain", detail
    if comparison["outcome"] == "agrees":
        return "no_counterexample", detail
    if "uncertain" in (admitted["status"], effect["rule"], comparison["outcome"]):
        return "uncertain", detail
    return "counterexample", detail


def alternatives(call, prefix, skill, row, evidence, setup, previous=None):
    status, detail = _one_alternative(call, prefix, skill, row, evidence, setup, previous)
    invalid = (status == "alternative_excluded" or
               (status == "no_counterexample" and detail.get("case_scope", {}).get("scope") != "within" and
                ("effect" in detail or "admission" in detail)))
    if invalid and previous is None:
        retry_status, retry = _one_alternative(call, f"{prefix}-second", skill, row, evidence, setup,
                                               {key: value for key, value in detail.items()
                                                if key != "first_candidate"})
        return retry_status, {**(retry or {}), "first_candidate": detail}
    return status, detail


_ARITHMETIC_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Name, ast.Load,
                     ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.UAdd, ast.USub)


def arithmetic_expression(expression, variables):
    """True only for scalar arithmetic over the declared variable names."""
    try:
        tree = ast.parse(expression.strip().replace("^", "**"), mode="eval")
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if not isinstance(node, _ARITHMETIC_NODES):
            return False
        if isinstance(node, ast.Constant) and type(node.value) not in (int, float):
            return False
        if isinstance(node, ast.Name) and node.id not in variables:
            return False
    return True


def formal_call(call, name, skill, packet, key, shape, expression):
    schema = obj(**{key: {"anyOf": [shape, {"type": "null"}]}})
    for attempt in range(2):
        value = call(name if not attempt else f"{name}-contract", skill, packet, schema, 850)[key]
        if value is None:
            return None
        variables = {variable["name"] for variable in value.get("variables", [])}
        variables.update(variable["name"] for variable in packet.get("variables", [])
                         if isinstance(variable, dict) and "name" in variable)
        expressions = [value[expression], *(comparison[side] for comparison in value["assumptions"]
                                            for side in ("left", "right"))]
        if all(arithmetic_expression(term, variables) for term in expressions):
            return value
        packet = {**packet, "contract_correction": {
            "error": "Only computable arithmetic over declared scalar variables belongs in expressions and "
                     "comparisons. Return the determined quantity as a right-hand-side expression, not an "
                     "equation; move prose definitions into variables. Functions, units, tuples, percentages "
                     "and relations are not arithmetic.",
            "previous": value}}
    return None


def _validate_assumptions(assumptions, source_text, target, setup, verified_texts):
    usable, rejected = [], []
    for assumption in assumptions:
        role = assumption.get("role", "unestablished")
        quote = assumption.get("quote", "").strip()
        if role == "unestablished":
            rejected.append({"role": role, "quote": quote})
            continue
        if role == "source_condition":
            ok = bool(quote) and resolve_quote(source_text, quote) is not None
        elif role == "hypothetical":
            ok = bool(quote) and any(resolve_quote(text, quote) for text in (target, *setup.values()))
        elif role == "verified_intermediate":
            ok = bool(quote) and any(resolve_quote(text, quote) for text in verified_texts)
        elif role in {"definition", "physical_constraint"}:
            ok = True
        else:
            ok = False
        if ok:
            usable.append({key: assumption[key] for key in ("left", "operator", "right")})
        else:
            rejected.append({"role": role, "quote": quote})
    return usable, rejected


def dependencies(call, prefix, skill, row, evidence, setup, verified_texts=()):
    source = formal_call(call, f"{prefix}-law", skill("source-law"), {"evidence": evidence},
                         "law", LAW, "expression")
    if not source:
        return "not_formalized", None
    if source["source_id"] not in evidence:
        return "not_formalized", {"law": source, "invalid_source_id": source["source_id"]}
    source_assumptions, rejected = _validate_assumptions(
        source["assumptions"], evidence[source["source_id"]], row["text"], setup, verified_texts)
    if rejected:
        return "not_formalized", {"law": source, "invalid_assumptions": rejected}
    scope = call(f"{prefix}-explicit-fixed", skill("explicit-fixed"),
                 {"target": row["text"], "setup": setup, "variables": source["variables"]}, FIXED, 550)
    try:
        fixed = explicit_fixed(scope["fixed"], row["text"], setup, source["variables"])
    except ValueError as error:
        return "not_formalized", {"law": source, "fixed_error": str(error),
                                  "explicit_fixed": scope["fixed"]}
    packet = {"target": row["text"], "variables": source["variables"], "setup": setup}
    for attempt in range(2):
        suffix = "-scope" if attempt else ""
        target = formal_call(call, f"{prefix}-predictor{suffix}", skill("predictor"),
                             packet, "predictor", PREDICTOR, "predictor")
        detail = {"law": source, "predictor": target, "explicit_fixed": scope["fixed"]}
        if not target:
            return "not_formalized", detail
        target_assumptions, rejected = _validate_assumptions(
            target["assumptions"], evidence[source["source_id"]], row["text"], setup, verified_texts)
        if rejected:
            detail["invalid_target_assumptions"] = rejected
            return "not_formalized", detail
        try:
            witness = search_dependency(source["expression"], target["predictor"], target["relation"],
                                        fixed=fixed,
                                        assumptions=[*source_assumptions, *target_assumptions])
        except (ValueError, ArithmeticError) as error:
            detail["witness_error"] = str(error)
            return "not_formalized", detail
        detail["witness"] = witness
        fidelity = obj(status=choices("faithful", "unfaithful", "uncertain"), reason=TEXT)
        checked_target = call(f"{prefix}-target-fidelity{suffix}", skill("target-fidelity"),
                              {**packet, "predictor": target, "explicit_fixed": scope["fixed"]},
                              fidelity, 600)
        detail["target_fidelity"] = checked_target
        if checked_target["status"] == "uncertain":
            return "uncertain", detail
        if checked_target["status"] == "faithful":
            if not witness:
                return "no_witness_in_grid", detail
            checked_source = call(f"{prefix}-source-fidelity{suffix}", skill("source-fidelity"),
                                  {"law": source, "evidence": evidence}, fidelity, 600)
            detail["source_fidelity"] = checked_source
            if checked_source["status"] != "faithful":
                return "uncertain", detail
            admitted = call(f"{prefix}-mapping{suffix}", skill("mapping-check"),
                            {"law": source, "setup": setup, "evidence": evidence,
                             "assignments": {key: witness[key] for key in ("first", "second")}},
                            obj(status=choices("admissible", "inadmissible", "uncertain"), reason=TEXT), 600)
            detail["case_admissibility"] = admitted
            return ("counterexample" if admitted["status"] == "admissible" else "uncertain"), detail
        packet = {**packet, "rejected_mapping": target, "scope_objection": checked_target["reason"]}
    return "uncertain", detail


def _checked(call, name, skill, packet, item, tokens):
    schema = obj(status=choices("supported", "requires_premise", "uncertain"),
                 evidence_ids=seq(choices(*item["allowed"]) if item["allowed"] else ID, 0, 4),
                 reason=TEXT)
    for attempt in range(2):
        try:
            result = call(name if not attempt else f"{name}-contract", skill, packet, schema, tokens)
            if set(result["evidence_ids"]) <= set(item["allowed"]):
                return result
            correction = {"error": "Cite only evidence authorized for this item.",
                          "previous": result}
        except (ModelResponseError, ModelOutputLimit) as error:
            correction = {"error": str(error),
                          "saved_raw_response": getattr(error, "raw_path", None)}
        packet = {**packet, "contract_correction": correction}
    raise ValueError(f"{name}: focused check contract failed")


def dependency_check(call, prefix, skill, item, evidence, setup):
    return _checked(call, f"{prefix}-dependency-check", skill("dependency-check"),
                    {"target": item["text"], "evidence": evidence, "setup": setup}, item, 700)


def integrity_check(call, prefix, skill, kind, item, evidence):
    return _checked(call, f"{prefix}-{kind}", skill(kind),
                    {"target": item["text"], "evidence": evidence}, item, 650)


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


def calculation_support(claim, gaps, results):
    """True when every named gap is a verified calculation restated by the claim."""
    if not gaps or not set(gaps) <= set(results):
        return False
    numbers = []
    for token in re.findall(r"\d[\d,]*(?:\.\d+)?", claim):
        try:
            numbers.append(float(token.replace(",", "")))
        except ValueError:
            return False
    if not numbers:
        return False
    for gap in gaps:
        value = float(results[gap])
        scaled = (value, value / 1e3, value / 1e6)
        if not any(any(abs(number - target) <= 1e-9 * max(1.0, abs(target))
                       for target in scaled) for number in numbers):
            return False
    return True


def _normalize_audit(result, rows):
    """A supported verdict that needs an uncited span is not support as written."""
    for row in rows:
        item = result[row["id"]]
        if item["status"] == "supported" and item["gap_ids"]:
            item["status"] = "requires_premise"
            item["contract_adjustment"] = (
                "A supported verdict named an uncited gap; treated as requiring that premise.")
    return result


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
            result = _normalize_audit(result, rows)
            errors = {row["id"]: error for row in rows
                      if (error := row_contract(row, result[row["id"]], texts))}
            if not errors:
                return result
            correction = {"errors": errors, "previous_response": result}
        except (ModelResponseError, ModelOutputLimit) as error:
            correction = {"error": str(error),
                          "saved_raw_response": getattr(error, "raw_path", None)}
        packet = {**packet, "contract_correction": correction}
    raise ValueError(f"scoped audit contract failed: {correction}")


def brief_graph(brief):
    """Reject self, forward and circular step support in the declared outline."""
    content = brief["content"]
    sections = {"intro": content["introduction"]}
    sections.update({f"step-{index + 1}": step for index, step in enumerate(content.get("steps") or [])})
    sections["conclusion"] = content["conclusion"]
    order = {key: index for index, key in enumerate(sections)}
    nodes = {}
    for key, section in sections.items():
        requires = list(section.get("requires") or [])
        nodes[key] = {"role": "source_unit" if not requires else "verified_intermediate",
                      "text": "", "depends_on": requires}
    for key, section in sections.items():
        requires = list(section.get("requires") or [])
        for parent in requires:
            if parent not in nodes:
                raise ValueError(f"{key}: unknown prerequisite {parent}")
            if order[parent] >= order[key]:
                raise ValueError(f"{key}: prerequisite {parent} is not earlier in the outline")
        validate_dependencies(key, nodes, requires)


def review_scoped(out, call, request, pack, brief, label):
    from .reviewer_v8 import _add, _skill_sha, _synth, _span_texts, sections_for

    content = brief["content"]
    facts = {fact["id"]: fact for fact in content["facts"]}
    texts = _span_texts(pack)
    findings, errors, challenges, uncertain = [], [], [], []
    fact_records, prose_records, verified_facts, calculation_operands = {}, [], {}, {}
    calculation_results = {}
    names = ("audit", "source-law", "predictor", "explicit-fixed", "mapping-check", "direct-inference",
             "counterexample-finding", "dependency-check", "attribution", "ordering",
             "alternative", "admission", "effect", "case-scope", "outcome-comparison",
             "source-fidelity", "target-fidelity")

    def skill(name):
        return _synth() / f"scoped-{name}.md"

    def row(key, text, allowed):
        return {"id": key, "text": text, "allowed": sorted(set(allowed) & texts.keys())}

    def consider(item, result, *, worked=False, field=(), prose=False):
        key = item["id"]
        status = result["status"]
        prefix = f"scoped-{label}-{slug(key)}"
        if (status == "requires_premise" and set(result["gap_ids"]) <= set(item["allowed"])
                and calculation_support(item["text"], result["gap_ids"], calculation_results)):
            result = {**result, "status": "supported", "gap_ids": [],
                      "evidence_ids": sorted(set(result["evidence_ids"]) | set(result["gap_ids"])),
                      "reason": result["reason"] + " The numerical result matches the verified calculation."}
            status = "supported"
        if field and status == "requires_premise" and not result["gap_ids"] and item["allowed"]:
            inference = call(f"{prefix}-direct", skill("direct-inference"),
                             {"target": item["text"], "setup": setup if worked else {},
                              "evidence": {ref: texts[ref] for ref in item["allowed"]}},
                             obj(status=choices("supported", "requires_premise", "uncertain"),
                                 reason=TEXT, evidence_ids=seq(choices(*item["allowed"]), 0, 4)), 700)
            candidate = {**result, **inference}
            if error := row_contract(item, candidate, texts):
                raise ValueError(f"{key}: {error}")
            challenges.append({"location": key, "status": "direct_inference_review", "trace": inference})
            result, status = candidate, candidate["status"]
        if status == "uncertain":
            uncertain.append(key)
        elif status in {"requires_premise", "contradicted"}:
            _add(findings, "missing_evidence" if result["gap_ids"] else "fidelity",
                 key, result["reason"], "Supply the missing support or qualify the claim.", result["gap_ids"])
        if status != "supported":
            return
        evidence = {ref: texts[ref] for ref in item["allowed"]
                    if ref not in verified_facts and ref not in calculation_operands}
        if prose and NUMERIC.search(item["text"]) and GROUP.search(item["text"]):
            check = integrity_check(call, prefix, skill, "attribution", item, evidence)
            challenges.append({"location": key, "status": f"attribution_{check['status']}", "trace": check})
            if check["status"] == "uncertain":
                uncertain.append(key)
            elif check["status"] == "requires_premise":
                _add(findings, "fidelity", key, check["reason"],
                     "Attribute the result only to the population the evidence reports.", check["evidence_ids"])
        if prose and ORDER.search(item["text"]):
            check = integrity_check(call, prefix, skill, "ordering", item, evidence)
            challenges.append({"location": key, "status": f"ordering_{check['status']}", "trace": check})
            if check["status"] == "uncertain":
                uncertain.append(key)
            elif check["status"] == "requires_premise":
                _add(findings, "fidelity", key, check["reason"],
                     "State only the order the evidence establishes.", check["evidence_ids"])
        if result["challenge"] == "dependency":
            outcome, trace = dependencies(call, prefix, skill, item, evidence, setup if worked else {},
                                          tuple(texts[ref] for ref in verified_facts))
            challenges.append({"location": key, "status": outcome, "trace": trace})
            if outcome == "counterexample":
                report = call(f"{prefix}-finding", skill("counterexample-finding"),
                              {"target": item["text"], "candidate_field": field,
                               "witness": {key: value for key, value in trace.items()
                                           if key != "first_candidate"}, "evidence": evidence},
                              obj(observation=TEXT, correction=TEXT), 650)
                _add(findings, "missing_step", key, report["observation"],
                     report["correction"], result["evidence_ids"])
            elif outcome in {"uncertain", "not_formalized", "no_witness_in_grid"}:
                check = dependency_check(call, prefix, skill, item, evidence, setup if worked else {})
                challenges.append({"location": key, "status": f"dependency_{check['status']}", "trace": check})
                if check["status"] == "uncertain":
                    uncertain.append(key)
                elif check["status"] == "requires_premise":
                    _add(findings, "missing_step", key, check["reason"],
                         "Identify the additional input the source law requires, or qualify the claim.",
                         check["evidence_ids"])
        elif worked:
            outcome, trace = alternatives(call, prefix, skill, item, evidence, setup)
            challenges.append({"location": key, "status": outcome, "trace": trace})
            if outcome == "counterexample":
                report = call(f"{prefix}-finding", skill("counterexample-finding"),
                              {"target": item["text"], "candidate_field": field,
                               "witness": {key: value for key, value in trace.items()
                                           if key != "first_candidate"}, "evidence": evidence},
                              obj(observation=TEXT, correction=TEXT), 650)
                _add(findings, "missing_step", key, report["observation"],
                     report["correction"], result["evidence_ids"])
            elif outcome == "unresolved_scope":
                alternative = (trace or {}).get("alternative") or {}
                scope = (trace or {}).get("case_scope") or {}
                changed = alternative.get("changed_variable", "a decisive input")
                change = alternative.get("changed_input", "a different value")
                case = alternative.get("case", "the opposite outcome")
                observation = (f"The target predicts '{item['text'][:180]}' but the prediction is not "
                               f"determined as written: {changed} is not fixed by the setup, and the "
                               f"hypothetical case ({change}) gives {case}, which conflicts with the target. "
                               f"Scope check: {scope.get('reason', 'unanchored')}")
                _add(findings, "fidelity", key, observation,
                     f"State the value or range of {changed}, or qualify the prediction.",
                     result["evidence_ids"])
            elif outcome == "uncertain":
                uncertain.append(key)

    def slug(key):
        return key.replace("/", "-").replace("[", "-").replace("]", "")

    setup = {key: value for key, value in (content.get("example") or {}).items()
             if key in {"scenario", "assumptions"}}
    context = {"question": request["question"], "audience": request["audience"]}
    try:
        brief_graph(brief)
        verified_calculations = []
        for derivation in content.get("derivations", []):
            expression, result = derivation["expression"], derivation["result"]
            check_equation(expression, result, allow_powers=True)
            verified_calculations.append(derivation["id"])
            calculation_operands[derivation["id"]] = set(derivation["operands"])
            calculation_results[derivation["id"]] = result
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
        unverified = set(uncertain) | {finding["location"] for finding in findings}
        for fact in fact_rows:
            key = fact["id"]
            assessment = fact_records[key]
            if assessment["status"] in {"supported", "source_limit"} and key not in unverified:
                ref = f"verified-{key.split('/')[-1]}"
                verified_facts[ref] = assessment["evidence_ids"]
                scope = facts[key.split("/")[-1]].get("scope")
                texts[ref] = fact["text"] + (f" Scope: {scope}" if scope else "")
        context["verified_fact_ids"] = sorted(verified_facts)
        for section in sections_for(brief):
            allowed = set(section["origin_ids"])
            for key in section["fact_ids"]:
                if f"verified-{key}" in verified_facts:
                    allowed.add(f"verified-{key}")
                allowed.update(facts[key]["evidence_ids"])
            allowed.update(ref for ref, operands in calculation_operands.items()
                           if operands and operands <= allowed)
            loc = section["location"]
            worked = loc.startswith("example/")
            items = [row(f"{loc}[{i}]", sentence, allowed) for i, sentence in enumerate(section["sentences"])]
            for start in range(0, len(items), 4):
                group = items[start:start + 4]
                result = audit_group(call, f"scoped-{label}-{slug(loc)}-{start:02}", skill, group, texts,
                                     context, setup if worked else {})
                prose_records.append({"sections": [loc], "result": result})
                for item in group:
                    consider(item, result[item["id"]], worked=loc == "example/result",
                             field=section["sentences"], prose=True)
    except (ValueError, RuntimeError, OSError, ArithmeticError) as error:
        errors.append({"kind": "reviewer_error", "observation": str(error), "location": label})

    decision = ("reviewer_error" if errors else "reject" if findings else "withhold" if uncertain else "accept")
    witnesses = [
        {"location": loc, "span": key, "start": 0, "end": len(texts[key]), "quote": texts[key],
         **({"role": "verified_fact", "evidence_ids": verified_facts[key]} if key in verified_facts else {}),
         **({"role": "verified_calculation", "evidence_ids": sorted(calculation_operands[key])}
            if key in calculation_operands else {})}
        for group in [fact_records, *(record["result"] for record in prose_records)]
        for loc, result in group.items() for key in result["evidence_ids"]
    ]
    record = {"schema_version": "ReviewerScoped/2", "decision": decision, "status": decision,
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
