"""Independent brief review v8: fact/citation audit and prose/reasoning audit.

The model owns semantic judgments. This module enforces the objective contract:
own-citation subsets, exact support quotations, sentence coverage, valid
structured output, and checkable arithmetic.
"""
from fractions import Fraction
import hashlib
import os
import re
from pathlib import Path

from .arithmetic import calculate
from .contracts import ID, canonical, check_equation, choices, digest, obj, save, seq
from .evidence_refs import quote_key as _quote_key, resolve_quote


SKILL_FACTS = "skills/synthesize/semantic-review-facts-v2.md"
SKILL_PROSE = "skills/synthesize/semantic-review-prose-v2.md"
REVIEW_PROFILES = ("v8", "scoped", "dual", "educational")
SYNTH = None  # resolved lazily from the installed package path


def _synth():
    global SYNTH
    if SYNTH is None:
        SYNTH = Path(__file__).resolve().parent.parent / "skills/synthesize"
    return SYNTH


def _skill_sha(relative):
    return hashlib.sha256((Path(__file__).resolve().parent.parent / relative).read_bytes()).hexdigest()


def reviewer_fingerprint(profile):
    """Bind a qualification to the reviewer's executable rules and prompts."""
    names = ["reviewer_v8", "arithmetic", "contracts", "evidence_refs", "runtime"]
    skills = [SKILL_FACTS, SKILL_PROSE]
    if profile in {"scoped", "dual", "educational"}:
        names.extend(("reviewer_scoped", "proof_refs"))
        if profile in {"dual", "educational"}:
            names.append("reviewer_dual")
        skills = [f"skills/synthesize/{path.name}" for path in sorted(_synth().glob(f"{profile}-*.md"))]
    elif profile != "v8":
        raise ValueError(f"unknown reviewer profile: {profile}")
    files = [f"briefgen/{name}.py" for name in names] + skills
    if profile == "educational":
        files.extend(("briefgen/educational_quality.py", "briefgen/semantic.py", "briefgen/repair_budget.py",
                      "benchmarks/educational-quality-v1.json", "skills/synthesize/semantic-repair.md",
                      "skills/synthesize/semantic-patch.md"))
    return digest({"profile": profile, "files": {name: _skill_sha(name) for name in files}})


FINDING_V8 = obj(
    kind=choices("missing_evidence", "missing_step", "fidelity", "clarity", "capability", "editorial"),
    location={"type": "string", "minLength": 1, "maxLength": 160},
    observation={"type": "string", "minLength": 1, "maxLength": 800},
    correction={"type": "string", "minLength": 1, "maxLength": 500},
    evidence_ids=seq(ID, 0, 8),
)


def _prompt_passage(row):
    return {**{key: value for key, value in row.items() if key != "context"}}


def _review_passage(row):
    """Only the quoted span is sent; adjacent context is not evidence."""
    return {key: row[key] for key in ("id", "source_id", "quote") if key in row}


def _span_texts(packet):
    """The cited unit is `quote`; surrounding context is orientation only."""
    texts = {}
    for row in packet["passages"]:
        texts[row["id"]] = row.get("quote", "")
    for row in packet.get("material", []):
        if row.get("status") in {"approved", "hypothetical"}:
            texts[row["id"]] = row["text"]
    return texts


STOPWORDS = set("""a an the and or but nor so of to in on at by for with from into onto over under
about as is are was were be been being it its this that these those their there they them
we our you your he she his her i not no than then when while which who whom whose what
can could may might must shall should will would do does did have has had also such very
more most less least other another same each any all both either neither only just even
because if unless until since although though whereas therefore thus hence""".split())


def _content_tokens(text):
    tokens = re.findall(r"[a-z0-9']+", (text or "").lower())
    result = []
    for token in tokens:
        if len(token) < 4 or token in STOPWORDS:
            continue
        if token.endswith("'s"):
            token = token[:-2]
        elif len(token) > 4 and token.endswith("ies"):
            token = token[:-3] + "y"
        elif len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        result.append(token)
    return result


def uncovered_terms(fact, texts):
    """Proposition terms absent from the fact's own cited spans.

    This is a prompt to check, not a verdict: a paraphrase or a shown
    derivation may legitimately establish a term that is not quoted.
    """
    own = set()
    for key in fact["evidence_ids"]:
        own.update(_content_tokens(texts.get(key, "")))
    terms = list(dict.fromkeys(_content_tokens(fact["proposition"])))
    return [term for term in terms if term not in own][:12]


def _split_sentences(text):
    text = (text or "").strip()
    if not text:
        return []
    return [part.strip() for part in
            re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“(\[])', text) if part.strip()]


def _field(location, text, fact_ids, origin_ids=()):
    sentences = _split_sentences(text)
    if not sentences:
        return None
    return {"location": location, "sentences": sentences,
            "fact_ids": list(dict.fromkeys(fact_ids)), "origin_ids": list(dict.fromkeys(origin_ids))}


def sections_for(brief):
    content = brief["content"]
    steps = content.get("steps") or []
    fields = [
        _field("introduction", content["introduction"]["explanation"], content["introduction"]["fact_ids"]),
        *(_field(f"steps/{index}", step["explanation"], step["fact_ids"])
          for index, step in enumerate(steps)),
        _field("conclusion", content["conclusion"]["explanation"], content["conclusion"]["fact_ids"]),
    ]
    # Term definitions are standard glosses bound to a first-use step; the
    # prose audit covers the explanatory sections the request names. A
    # definition is still checked against its facts by the fact audit.
    visible = content.get("visible_relationships") or []
    fields.extend(_field(f"visible_relationships/{index}", row["description"], row["fact_ids"])
                  for index, row in enumerate(visible))
    example = content.get("example")
    if example:
        example_facts = []
        for step_id in example.get("steps", []):
            suffix = step_id.rsplit("-", 1)[-1]
            if suffix.isdigit() and 1 <= int(suffix) <= len(steps):
                example_facts.extend(steps[int(suffix) - 1]["fact_ids"])
        origin = example.get("origin", [])
        for name in ("scenario", "assumptions", "result", "limits"):
            fields.append(_field(f"example/{name}", example[name], example_facts, origin))
    transfer = content.get("transfer")
    if transfer:
        for name in ("question", "answer", "reasoning"):
            fields.append(_field(f"transfer/{name}", transfer[name], transfer["fact_ids"]))
    return [field for field in fields if field]


def group_sections(sections, texts, fact_rows, budget=18000, max_sentences=12):
    groups = []
    current = []
    seen = set()
    current_cost = 0
    current_sentences = 0
    for section in sections:
        if section["location"] == "example/result":
            if current:
                groups.append(current)
            groups.append([section])
            current, seen, current_cost, current_sentences = [], set(), 0, 0
            continue
        evidence = set(section["origin_ids"])
        for fact_id in section["fact_ids"]:
            evidence.update(fact_rows[fact_id]["evidence_ids"])
        added = sum(len(texts.get(key, "")) for key in evidence - seen)
        cost = len(" ".join(section["sentences"])) + added
        if current and (current_cost + cost > budget or current_sentences + len(section["sentences"]) > max_sentences):
            groups.append(current)
            current, seen, current_cost, current_sentences = [], set(), 0, 0
            cost = len(" ".join(section["sentences"])) + sum(len(texts.get(key, "")) for key in evidence)
        current.append(section)
        seen |= evidence
        current_cost += cost
        current_sentences += len(section["sentences"])
    if current:
        groups.append(current)
    return groups


def _evidence_index(packet, evidence_ids):
    index = []
    for row in packet["passages"]:
        if row["id"] in evidence_ids:
            continue
        quote = " ".join(row.get("quote", "").split())
        index.append({"id": row["id"], "source_id": row.get("source_id"),
                      "preview": quote[:200]})
    for row in packet.get("material", []):
        if row["id"] in evidence_ids:
            continue
        index.append({"id": row["id"], "source_id": row.get("source_id"),
                      "preview": " ".join(row.get("text", "").split())[:200]})
    return index


def _group_packet(packet, group, texts):
    fact_ids = {fid for section in group for fid in section["fact_ids"]}
    origin_ids = sorted({oid for section in group for oid in section["origin_ids"]})
    evidence_ids = set(origin_ids)
    for fid in fact_ids:
        evidence_ids.update(packet["facts_by_id"][fid]["evidence_ids"])
    fact_ids = sorted(fact_ids | {
        fid for fid, fact in packet["facts_by_id"].items()
        if fact["evidence_ids"] and set(fact["evidence_ids"]) <= evidence_ids
    })
    # The grouping budget can split a case across calls. Show the whole case
    # so a result can be checked against what its setup actually specifies.
    content = packet["brief"]["content"]
    case_context = {key: content[key] for key in ("example", "transfer")
                    if content.get(key) and any(
                        section["location"].startswith(f"{key}/") for section in group)}
    return {
        "request": packet["request"],
        "sources": packet["sources"],
        "facts": [dict(packet["facts_by_id"][fid],
                       uncovered_terms=uncovered_terms(packet["facts_by_id"][fid], texts))
                  for fid in fact_ids],
        "passages": [_review_passage(row) for row in packet["passages"] if row["id"] in evidence_ids],
        "material": [row for row in packet.get("material", []) if row["id"] in origin_ids],
        "evidence_index": _evidence_index(packet, evidence_ids),
        "sections": [{"location": section["location"],
                      "fact_ids": section["fact_ids"],
                      "sentences": [{"index": i, "text": sentence}
                                    for i, sentence in enumerate(section["sentences"])]}
                     for section in group],
        "case_context": case_context,
        "derivations": content.get("derivations", []),
        "fact_ids": fact_ids,
        "evidence_ids": sorted(evidence_ids),
    }


def _fact_groups(facts, texts, budget=9000):
    groups = []
    current, cost, seen = [], 0, set()
    for fact in facts:
        evidence = set(fact["evidence_ids"])
        added = sum(len(texts.get(key, "")) for key in evidence - seen)
        own = len(fact["proposition"]) + added
        if current and cost + own > budget:
            groups.append(current)
            current, cost, seen = [], 0, set()
            own = len(fact["proposition"]) + sum(len(texts.get(key, "")) for key in evidence)
        current.append(fact)
        seen |= evidence
        cost += own
    if current:
        groups.append(current)
    return groups


def _fact_packet(packet, group, brief, cited_only=False):
    """Expose every retrieved span so a gap can be named precisely.

    The generation schema still restricts each fact's support spans to that
    fact's own citations, so seeing another span cannot silently widen it.
    """
    cited = {key for fact in group for key in fact["evidence_ids"]}
    passages = packet["passages"] if not cited_only else [
        row for row in packet["passages"] if row["id"] in cited]
    material = packet.get("material", []) if not cited_only else [
        row for row in packet.get("material", []) if row["id"] in cited]
    return {
        "request": packet["request"],
        "sources": packet["sources"],
        "facts": [dict(fact, uncovered_terms=uncovered_terms(fact, packet["texts"]))
                  for fact in group],
        "passages": [_review_passage(row) for row in passages],
        "material": material,
        "derivations": brief["content"].get("derivations", []),
    }


def _contract_corrections(errors):
    """Turn contract failures into targeted, actionable retry instructions."""
    rows = []
    for error in errors:
        row = {"location": error["location"], "problem": error["observation"]}
        for key in ("rejected_quote", "exact_text", "span", "spans",
                    "missing_facts", "unknown_fact_ids"):
            if error.get(key):
                row[key] = error[key]
        if row not in rows:
            rows.append(row)
    return rows


def _review_facts(out, call, packet, brief, label, tokens=3000, corrections=None, tag=""):
    facts = brief["content"]["facts"]
    full = _fact_packet(packet, facts, brief)
    chunks = [facts] if len(canonical(full)) <= 26000 else _fact_groups(facts, packet["texts"])
    try:
        return _review_fact_chunks(out, call, packet, brief, label, chunks, full, tokens, tag,
                                   corrections)
    except (ValueError, RuntimeError):
        if len(chunks) > 1:
            raise
        # A single oversized call is retried as cited-only fact groups.
        return _review_fact_chunks(out, call, packet, brief, label,
                                   _fact_groups(facts, packet["texts"]), full, tokens,
                                   tag + "-retry", corrections, cited_only=True)


def _review_fact_chunks(out, call, packet, brief, label, chunks, full, tokens, tag, corrections,
                        *, cited_only=False):
    merged = {"assessments": {}, "findings": []}
    for index, group in enumerate(chunks):
        assessments = {}
        for fact in group:
            allowed = fact["evidence_ids"]
            spans = seq(choices(*allowed), 0, 6) if allowed else seq(ID, 0, 0)
            assessments[fact["id"]] = obj(
                spans=spans,
                support_quotes=seq(obj(span=ID, quote={"type": "string", "minLength": 1, "maxLength": 300}),
                                   0, 3),
                verdict=choices("supported", "derived", "unsupported"),
                derivation={"type": ["string", "null"], "maxLength": 400},
                reasoning={"type": "string", "minLength": 1, "maxLength": 240},
            )
        schema = obj(assessments=obj(**assessments), findings=seq(FINDING_V8, 0, 8))
        packet_facts = (_fact_packet(packet, group, brief, cited_only=True)
                        if cited_only or len(chunks) > 1 else full)
        if corrections:
            packet_facts = {**packet_facts, "contract_corrections": corrections}
        result = call(f"web-facts-{label}{tag}-{index:02}", _synth() / "semantic-review-facts-v2.md",
                      packet_facts, schema, tokens)
        save(out / f"facts-{label}{tag}-{index:02}.json", result)
        merged["assessments"].update(result["assessments"])
        merged["findings"].extend(result["findings"])
    return merged


def _review_prose(out, call, packet, group, index, label, tokens=3000, corrections=None):
    suffix = f"{index:02}" if isinstance(index, int) else str(index)
    group_packet = _group_packet(packet, group, packet["texts"])
    if corrections:
        group_packet = {**group_packet, "contract_corrections": corrections}
    fact_ids = group_packet["fact_ids"]
    evidence_ids = group_packet["evidence_ids"]
    total = sum(len(section["sentences"]) for section in group)
    case_fields = {}
    if any(section["location"] == "example/result" for section in group):
        case_fields["case_condition"] = obj(
            status=choices("established", "missing", "not_applicable"),
            condition={"type": "string", "maxLength": 180},
            case_quote={"type": "string", "maxLength": 260},
        )
    claim = obj(
        location=choices(*[section["location"] for section in group]),
        sentence_index={"type": "integer", "minimum": 0},
        quote={"type": "string", "minLength": 1, "maxLength": 260},
        material={"type": "boolean"},
        fact_ids=seq(choices(*fact_ids), 0, 8) if fact_ids else seq(ID, 0, 0),
        spans=seq(choices(*evidence_ids), 0, 8) if evidence_ids else seq(ID, 0, 0),
        support_quotes=seq(obj(span=ID, quote={"type": "string", "minLength": 1, "maxLength": 260}),
                           0, 2),
        verdict=choices("supported", "derived", "unsupported"),
        derivation={"type": ["string", "null"], "maxLength": 400},
        reasoning={"type": "string", "minLength": 1, "maxLength": 200},
        **case_fields,
    )
    schema = obj(claims=seq(claim, 1, max(8, min(80, total * 3))), findings=seq(FINDING_V8, 0, 8))
    result = call(f"web-prose-{label}-{suffix}", _synth() / "semantic-review-prose-v2.md",
                  group_packet, schema, tokens)
    save(out / f"prose-{label}-{suffix}.json", result)
    return result


def _add(findings, kind, location, observation, correction, evidence_ids=()):
    candidate = {"kind": kind, "location": location, "observation": observation,
                 "correction": correction, "evidence_ids": list(dict.fromkeys(evidence_ids))}
    if candidate not in findings:
        findings.append(candidate)


def _derivation_check(text, derivations, spans=()):
    if not text or not text.strip():
        return "invalid", "derived claim has no derivation"
    for row in derivations:
        if text.strip() == row["expression"].strip():
            try:
                check_equation(row["expression"], row["result"], allow_powers=True)
            except (ValueError, ArithmeticError) as error:
                return "invalid", f"stored derivation arithmetic is not checkable: {error}"
            return "arithmetic_verified", "recomputed the referenced stored expression"
    normalized = text.replace("×", "*").replace("÷", "/").replace("−", "-")
    normalized = normalized.replace("–", "-").replace("—", "-").replace("≈", "=").replace("~", "=")
    normalized = re.sub(r"(?<=\d),(?=\d{3}\b)", "", normalized)
    match = re.match(r"^\s*(.+?)\s*=\s*(.+?)\s*$", normalized)
    if not match:
        if spans and len(normalized.strip()) >= 20 and re.search(r"[^\W\d_]{2,}", normalized):
            return "semantic_only", "cited qualitative rationale recorded; logic was assessed by the model"
        return "invalid", "derived claim has no substantive rationale or checkable calculation"
    right = re.match(r"^\s*([+-]?[0-9]+(?:\.[0-9]+)?)(?:…|\.\.\.)?\s*(%?)\s*$", match.group(2))
    if not right:
        return "equation_unverified", "equation result is not an independently checkable number"
    try:
        left_value = calculate(match.group(1).strip(), allow_powers=True)
        right_value = calculate(right.group(1))
        if right.group(2) == "%":
            right_value = right_value / 100
    except (ValueError, ArithmeticError) as error:
        return "equation_unverified", f"derivation arithmetic is not checkable: {error}"
    decimals = len(right.group(1).split(".")[1]) if "." in right.group(1) else 0
    truncated = "…" in match.group(2) or "..." in match.group(2)
    tolerance = Fraction(1, 10 ** decimals) if truncated else (
        Fraction(1, 2 * 10 ** decimals) if decimals else Fraction(0))
    if right.group(2) == "%":
        tolerance = tolerance / 100
    if abs(left_value - right_value) <= tolerance:
        return "arithmetic_verified", "numeric equality or reported rounding verified"
    return "invalid", f"arithmetic mismatch: {left_value} versus {right_value}"


def _verify_derivation(text, derivations, spans=()):
    status, reason = _derivation_check(text, derivations, spans)
    return status in {"arithmetic_verified", "semantic_only"}, reason


def check_facts(packet, brief, result):
    texts = _span_texts(packet)
    facts = {row["id"]: row for row in brief["content"]["facts"]}
    findings = list(result["findings"])
    errors = []
    for fact_id, assessment in result["assessments"].items():
        fact = facts[fact_id]
        allowed = set(fact["evidence_ids"])
        used = set(assessment["spans"])
        if not used <= allowed:
            _add(findings, "missing_evidence", f"facts/{fact_id}",
                 f"The fact cites only {sorted(allowed)} but the assessment used "
                 f"{sorted(used - allowed)}.",
                 "Cite the additional evidence explicitly or remove the unsupported words.",
                 used - allowed)
        for quote in assessment["support_quotes"]:
            span = quote["span"]
            if span not in used or span not in texts:
                errors.append({"kind": "reviewer_contract", "location": f"facts/{fact_id}",
                               "observation": f"support quote names an unavailable span {span}",
                               "span": span, "rejected_quote": quote["quote"]})
            elif resolve_quote(texts[span], quote["quote"]) is None:
                errors.append({"kind": "reviewer_contract", "location": f"facts/{fact_id}",
                               "observation": f"support quote is not an exact substring of {span}",
                               "span": span, "rejected_quote": quote["quote"],
                               "exact_text": texts[span]})
        if assessment["verdict"] == "unsupported":
            if not any(item["location"].startswith(f"facts/{fact_id}") for item in findings):
                _add(findings, "fidelity", f"facts/{fact_id}",
                     "The cited evidence does not support this proposition.",
                     "Remove the proposition or identify and cite evidence that supports it.")
        elif assessment["verdict"] == "supported" and not fact["evidence_ids"]:
            _add(findings, "missing_evidence", f"facts/{fact_id}",
                 "The fact has no cited evidence but is marked supported.",
                 "Cite evidence that establishes the proposition or remove it.")
        elif assessment["verdict"] == "supported":
            if not used:
                _add(findings, "missing_evidence", f"facts/{fact_id}",
                     "The fact is marked supported but no cited span was used.",
                     "Use the cited span that establishes the proposition or remove it.")
            elif not assessment["support_quotes"]:
                errors.append({"kind": "reviewer_contract", "location": f"facts/{fact_id}",
                               "observation": "supported fact returns no exact support quotation",
                               "spans": sorted(used)})
        elif assessment["verdict"] == "derived":
            ok, reason = _verify_derivation(assessment.get("derivation"),
                                            brief["content"].get("derivations", []), used)
            if not ok:
                _add(findings, "missing_step", f"facts/{fact_id}", reason,
                     "Show a checkable derivation or cite evidence that establishes the proposition.")
    missing = sorted(set(facts) - set(result["assessments"]))
    if missing:
        errors.append({"kind": "reviewer_contract", "location": "facts",
                       "observation": f"facts were not assessed: {missing}",
                       "missing_facts": missing})
    return findings, errors


def check_prose(packet, brief, group, result):
    texts = _span_texts(packet)
    facts = {row["id"]: row for row in brief["content"]["facts"]}
    section_by_location = {row["location"]: row for row in group}
    findings = list(result["findings"])
    errors = []
    covered = set()
    for claim in result["claims"]:
        location = claim["location"]
        section = section_by_location.get(location)
        if section is None:
            errors.append({"kind": "reviewer_contract", "location": location,
                           "observation": "claim names an unknown section"})
            continue
        index = claim["sentence_index"]
        if not 0 <= index < len(section["sentences"]):
            errors.append({"kind": "reviewer_contract", "location": location,
                           "observation": f"claim names sentence {index}, which does not exist"})
            continue
        sentence = section["sentences"][index]
        if resolve_quote(sentence, claim["quote"]) is None:
            errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                           "observation": "claim quote is not an exact substring of the sentence",
                           "rejected_quote": claim["quote"], "exact_text": sentence})
        covered.add((location, index))
        allowed = set(section["origin_ids"])
        unknown = []
        for fact_id in claim["fact_ids"]:
            if fact_id not in facts:
                unknown.append(fact_id)
            else:
                # A sentence may reuse an earlier fact; it still may not widen
                # that fact's citations.
                allowed.update(facts[fact_id]["evidence_ids"])
        if unknown:
            errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                           "observation": f"claim names fact IDs not declared for this section: {unknown}",
                           "unknown_fact_ids": unknown})
        used = set(claim["spans"])
        if not used <= allowed:
            _add(findings, "missing_evidence", f"{location}[{index}]",
                 f"The prose uses {sorted(used - allowed)} but its cited facts do not include "
                 f"that evidence.",
                 "Add the missing citation or remove the unsupported detail.",
                 used - allowed)
        if used and not claim["support_quotes"] and claim["verdict"] != "unsupported":
            errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                           "observation": "claim uses spans but returns no exact support quotation",
                           "spans": sorted(used)})
        for quote in claim["support_quotes"]:
            span = quote["span"]
            if span not in used or span not in texts:
                errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                               "observation": f"support quote names an unavailable span {span}",
                               "span": span, "rejected_quote": quote["quote"]})
            elif resolve_quote(texts[span], quote["quote"]) is None:
                errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                               "observation": f"support quote is not an exact substring of {span}",
                               "span": span, "rejected_quote": quote["quote"],
                               "exact_text": texts[span]})
        if claim.get("material", False) and claim["verdict"] == "supported" and not claim["fact_ids"] and not claim["spans"]:
            errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                           "observation": "material claim is marked supported with no cited fact or span; "
                           "separate any factual assertion from the scope limitation, then cite the "
                           "assertion, mark it unsupported, or mark a pure limitation non-material",
                           "rejected_quote": claim["quote"], "exact_text": sentence})
        if case_check := claim.get("case_condition"):
            condition = case_check["condition"].strip()
            quote = case_check["case_quote"]
            status = case_check["status"]
            example = brief["content"]["example"]
            setup = [example["scenario"], example["assumptions"], sentence]
            if status == "established" and (not condition or not any(
                    resolve_quote(text, quote) is not None for text in setup)):
                errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                               "observation": "established condition needs a name and exact case quotation",
                               "rejected_quote": case_check["case_quote"],
                               "exact_text": "\n".join(setup)})
            if status == "missing":
                if not condition or case_check["case_quote"] or claim["verdict"] != "unsupported":
                    errors.append({"kind": "reviewer_contract", "location": f"{location}[{index}]",
                                   "observation": "missing case condition needs a named premise, empty "
                                   "case_quote and unsupported verdict",
                                   "exact_text": sentence})
                else:
                    _add(findings, "missing_step", f"{location}[{index}]",
                         f"The example result {claim['quote']!r} depends on an unstated condition: {condition}.",
                         "State the condition as part of the hypothetical or qualify the result.", used)
        if claim["verdict"] == "unsupported":
            if not any(item["location"].startswith(f"{location}[{index}]") for item in findings):
                _add(findings, "fidelity", f"{location}[{index}]",
                     "No cited evidence or valid derivation supports this claim.",
                     "Remove the claim or supply the evidence that establishes it.")
        elif claim["verdict"] == "derived":
            ok, reason = _verify_derivation(claim.get("derivation"),
                                            brief["content"].get("derivations", []), used)
            if not ok:
                _add(findings, "missing_step", f"{location}[{index}]", reason,
                     "Show a checkable derivation or cite evidence that establishes the claim.")
    for section in group:
        for index in range(len(section["sentences"])):
            if (section["location"], index) not in covered:
                sentence = section["sentences"][index]
                errors.append({"kind": "reviewer_contract", "location": f"{section['location']}[{index}]",
                               "observation": "sentence was not audited",
                               "exact_text": sentence})
    return findings, errors


def build_packet(request, pack, brief):
    packet = {
        "request": request,
        "sources": [{"id": row["id"], "url": row["url"], "publisher": row["publisher"]}
                    for row in pack["sources"]],
        "passages": [_prompt_passage(row) for row in pack["passages"]],
        "material": pack.get("material", []),
        "brief": brief,
        "facts_by_id": {row["id"]: row for row in brief["content"]["facts"]},
    }
    packet["texts"] = _span_texts(packet)
    return packet


def _resolved_witnesses(texts, assessments):
    for location, assessment in assessments:
        used = set(assessment["spans"])
        for quote in assessment["support_quotes"]:
            span = quote["span"]
            if span not in used or span not in texts:
                continue
            if offsets := resolve_quote(texts[span], quote["quote"]):
                start, end = offsets
                yield {"location": location, "span": span, "start": start, "end": end,
                       "quote": texts[span][start:end]}


def review_bundle(out, call, request, assignment, pack, brief, label, budget=18000, *, profile=None):
    """Run the v8 fact and prose audits. Returns a durable review record."""
    profile = profile or os.getenv("BRIEFGEN_REVIEW_PROFILE", "v8")
    if profile in {"dual", "educational"}:
        from .reviewer_dual import review_dual
        return review_dual(out, call, request, pack, brief, label, budget, educational=profile == "educational")
    if profile == "scoped":
        from .reviewer_scoped import review_scoped
        return review_scoped(out, call, request, pack, brief, label)
    if profile != "v8":
        raise ValueError(f"unknown reviewer profile: {profile}")
    packet = build_packet(request, pack, brief)

    facts_result = _review_facts(out, call, packet, brief, label)
    findings, errors = check_facts(packet, brief, facts_result)
    contract_retries = 0
    if errors:
        try:
            retry = _review_facts(out, call, packet, brief, label,
                                  corrections=_contract_corrections(errors), tag="-contract")
        except (ValueError, RuntimeError):
            retry = None
        if retry is not None:
            retry_findings, retry_errors = check_facts(packet, brief, retry)
            contract_retries += 1
            facts_result, findings, errors = retry, retry_findings, retry_errors
    prose_results = []
    groups = group_sections(sections_for(brief), packet["texts"], packet["facts_by_id"], budget=budget)

    def reviewed(group, index):
        """Review one group; a contract failure earns one targeted retry."""
        nonlocal contract_retries
        result = _review_prose(out, call, packet, group, index, label)
        sub_findings, sub_errors = check_prose(packet, brief, group, result)
        if not sub_errors:
            return result, sub_findings, sub_errors
        suffix = f"{index:02}-contract" if isinstance(index, int) else f"{index}-contract"
        try:
            retry = _review_prose(out, call, packet, group, suffix, label,
                                  corrections=_contract_corrections(sub_errors))
        except (ValueError, RuntimeError):
            return result, sub_findings, sub_errors
        retry_findings, retry_errors = check_prose(packet, brief, group, retry)
        contract_retries += 1
        return retry, retry_findings, retry_errors

    for index, group in enumerate(groups):
        try:
            result, sub_findings, sub_errors = reviewed(group, index)
        except (ValueError, RuntimeError) as error:
            # A group that exceeds the context is split into its sections and
            # retried. The failed raw response remains in the receipt store.
            recovered = True
            if len(group) > 1:
                for sub_index, section in enumerate(group):
                    suffix = f"{index:02}s{sub_index:02}"
                    try:
                        sub, sub_findings, sub_errors = reviewed([section], suffix)
                    except (ValueError, RuntimeError) as sub_error:
                        recovered = False
                        errors.append({"kind": "reviewer_contract", "location": section["location"],
                                       "observation": f"section review failed: {sub_error}"})
                        continue
                    prose_results.append(([section], sub))
                    findings.extend(sub_findings)
                    errors.extend(sub_errors)
            else:
                recovered = False
            if not recovered:
                errors.append({"kind": "reviewer_contract", "location": f"group-{index}",
                               "observation": f"group review failed: {error}"})
            continue
        prose_results.append((group, result))
        findings.extend(sub_findings)
        errors.extend(sub_errors)

    seen = set()
    deduped = []
    for finding in findings:
        key = digest(finding)
        if key not in seen:
            seen.add(key)
            deduped.append(finding)
    seen = set()
    deduped_errors = []
    for error in errors:
        key = digest(error)
        if key not in seen:
            seen.add(key)
            deduped_errors.append(error)
    status = "reviewer_error" if deduped_errors else ("reject" if deduped else "accept")
    assessments = [(f"facts/{key}", item) for key, item in facts_result["assessments"].items()]
    assessments.extend((f"{claim['location']}[{claim['sentence_index']}]", claim)
                       for _, result in prose_results for claim in result["claims"])
    record = {
        "schema_version": "ReviewerV8/1",
        "brief_sha256": digest(brief),
        "facts_sha256": digest(facts_result),
        "prose_sha256": digest([result for _, result in prose_results]),
        "status": status,
        "decision": "accept" if status == "accept" else "reject" if status == "reject" else "reviewer_error",
        "findings": deduped,
        "errors": deduped_errors,
        "contract_retries": contract_retries,
        "resolved_witnesses": list(_resolved_witnesses(packet["texts"], assessments)),
        "derivation_checks": [
            {"location": location, "verification": status, "detail": detail}
            for location, item in assessments if item["verdict"] == "derived"
            for status, detail in [_derivation_check(
                item.get("derivation"), brief["content"].get("derivations", []), item["spans"])]
        ],
        "facts": facts_result,
        "prose": [{"sections": [section["location"] for section in group], "result": result}
                  for group, result in prose_results],
        "model": getattr(call, "identity", None),
        "skills": {
            "facts": {"path": SKILL_FACTS, "sha256": _skill_sha(SKILL_FACTS)},
            "prose": {"path": SKILL_PROSE, "sha256": _skill_sha(SKILL_PROSE)},
        },
    }
    save(out / f"review-v8-{label}.json", record)
    return record
