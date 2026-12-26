"""Contracts shared with the independent content intake."""
import hashlib
from difflib import SequenceMatcher
from itertools import count, islice
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from jsonschema import Draft202012Validator


def obj(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def seq(item, low=0, high=12):
    return {"type": "array", "items": item, "minItems": low, "maxItems": high}


def choices(*items):
    return {"enum": items}


TEXT = {"type": "string", "minLength": 1, "maxLength": 3000, "pattern": r"\S"}
ID = {"type": "string", "pattern": "^[a-z][a-z0-9_-]{0,63}$"}
HASH = {"type": "string", "pattern": "^[a-f0-9]{64}$"}
IDS = seq(ID, 1)
def version(name):
    return {"const": name}


MATERIAL = obj(id=ID, text=TEXT, status=choices("approved", "uncertain", "lead", "hypothetical"))
DELIVERY = obj(language=TEXT, tone=TEXT, account=ID, duration_kind=choices("target", "hard"),
               min_seconds={"type": "integer", "minimum": 20, "maximum": 300},
               max_seconds={"type": "integer", "minimum": 20, "maximum": 300})
REQUEST = obj(schema_version=version("TopicRequest/1"), question=TEXT, audience=TEXT,
              prior=TEXT, objective=TEXT, takeaway={"type": ["string", "null"]},
              scope=seq(TEXT), delivery=DELIVERY, material=seq(MATERIAL))
ASSIGNMENT = obj(clarification={"type": ["string", "null"]}, requirements=seq(obj(id=ID, question=TEXT), 1, 7),
                 searches=seq(TEXT, 2, 5))
PASSAGE = obj(id=ID, source_id=ID, quote=TEXT, start={"type": "integer", "minimum": 0},
              end={"type": "integer", "minimum": 1}, context=TEXT, requirements=IDS)
SOURCE = obj(id=ID, url=TEXT, publisher=TEXT, retrieved_at=TEXT, raw_sha256=HASH, text_sha256=HASH)
EVIDENCE = obj(schema_version=version("EvidencePack/1"), request_sha256=HASH, assignment_sha256=HASH,
               sources=seq(SOURCE, 1), passages=seq(PASSAGE, 1, 30), material=seq(MATERIAL))
WEB_EVIDENCE = obj(**{**EVIDENCE["properties"],
    "sources": {"type": "array", "items": SOURCE},
    "passages": {"type": "array", "items": PASSAGE}})
FACT = obj(id=ID, proposition=TEXT, scope=TEXT, evidence_ids=IDS, requirements=IDS)
STEP = obj(id=ID, explanation=TEXT, fact_ids=IDS, requires=seq(ID))
TERM = obj(term=TEXT, definition=TEXT, first_step=ID, fact_ids=IDS)
DERIVATION = obj(id=ID, expression=TEXT, result=TEXT, operands=IDS)
BODY = obj(introduction=STEP, facts=seq(FACT, 1, 14), steps=seq(STEP, 1, 9), terms=seq(TERM, 1),
           example=obj(origin=IDS, scenario=TEXT, assumptions=TEXT, steps=IDS, result=TEXT, limits=TEXT),
           derivations=seq(DERIVATION), conclusion=STEP,
           transfer=obj(question=TEXT, answer=TEXT, reasoning=TEXT, fact_ids=IDS),
           visible_relationships=seq(obj(id=ID, description=TEXT, fact_ids=IDS), 1, 8))
WEB_BODY = obj(**{**BODY["properties"],
    "facts": seq(obj(**{**FACT["properties"], "evidence_ids": seq(ID)}), 1, 14),
    **{name: {**BODY["properties"][name], "minItems": 0}
       for name in ("steps", "terms", "visible_relationships")},
    **{name: {"anyOf": [BODY["properties"][name], {"type": "null"}]}
       for name in ("example", "transfer")},
})
BRIEF = obj(schema_version=version("ContentBrief/1"), request_sha256=HASH, evidence_sha256=HASH,
            revision={"type": "integer", "minimum": 1}, content=BODY)
FINDING = obj(kind=choices("missing_evidence", "missing_step", "fidelity", "clarity", "capability", "editorial"),
              location=TEXT, observation=TEXT, correction=TEXT, evidence_ids=seq(ID))
CRITIQUE = obj(findings=seq(FINDING))
CONCISE_CRITIQUE = obj(findings=seq(
    obj(**{**FINDING["properties"], "location": {**TEXT, "maxLength": 100},
           "observation": {**TEXT, "maxLength": 320}, "correction": {**TEXT, "maxLength": 240},
           "evidence_ids": seq(ID, 0, 4)}), 0, 3))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read(path):
    return json.loads(path.read_text())


def request_input(path, plain=False):
    return {"schema_version": "TopicRequestText/1", "text": path.read_text()} if plain else read(path)


def save(path, value):
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(canonical(value) + b"\n")
        name = temporary.name
    Path(name).replace(path)


def validate(schema, value):
    error = next(Draft202012Validator(schema).iter_errors(value), None)
    if error is not None:
        path = "/" + "/".join(map(str, error.absolute_path))
        raise ValueError(f"{path}: {error.message}")
    return value


def index(rows):
    result = {row["id"]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("duplicate artifact IDs")
    return result


def index_evidence(material, passages, derivations=()):
    """A reference must have a single meaning even when a caller item is only a lead."""
    caller, excerpts, calculations = index(material), index(passages), index(derivations)
    if caller.keys() & excerpts.keys():
        raise ValueError("caller and passage IDs collide")
    if (caller.keys() | excerpts.keys()) & calculations.keys():
        raise ValueError("evidence and derivation IDs collide")
    return caller, excerpts, calculations


def available_ids(prefix, reserved):
    for i in count(1):
        key = f"{prefix}-{i}"
        if key not in reserved:
            yield key


def calculation_slots(packet):
    """Use the same eight available names for generated and precomputed examples."""
    caller, passages, _ = index_evidence(packet["request"]["material"], packet["passages"])
    return list(islice(available_ids("calc", caller.keys() | passages.keys()), 8))


def words(text):
    return re.findall(r"\w+", text.casefold())


def check_literal_transfer(question):
    """A changed example may change its number, not the arithmetic of a fixed number."""
    case = re.search(
        r"\bwhat if\s+(?:the (?:year|number)\s+)?(-?\d{1,12})\s+(?:were|was|is)\s+"
        r"(not\s+)?(?:evenly\s+)?divisible by\s+(-?\d{1,12})(?!\d|[.,]\d)",
        question, re.IGNORECASE,
    )
    if not case:
        return
    value, divisor = int(case[1]), int(case[3])
    if divisor == 0 or (value % divisor == 0) == bool(case[2]):
        raise ValueError(
            "transfer changes an arithmetic property of a fixed number; choose a different valid number instead"
        )


def reject_echoed_transfer(question, proposed):
    first, transfer = words(question), words(proposed)
    if first == transfer or SequenceMatcher(None, first, transfer, autojunk=False).ratio() >= .9:
        raise ValueError("transfer repeats the central question; ask for a prediction or application in a changed case")


WEB_PADDING = 180
EXCERPT_PADDING = 90


def passage_neighbors(passage):
    """Keep the selected occurrence when a short excerpt repeats in its own preview."""
    context, quote = passage["context"], passage["quote"]
    if not quote or quote not in context:
        raise ValueError("missing quotation in passage context")
    # add_passage names its shorter windows passage-N. Both offsets can
    # contain the same words, including at the very end of a 90-character window.
    sizes = (EXCERPT_PADDING, WEB_PADDING) if passage.get("id", "").startswith("passage-") else (
        WEB_PADDING, EXCERPT_PADDING)
    for padding in sizes:
        offset = min(int(passage["start"]), padding)
        if context.startswith(quote, offset) and len(context) <= offset + len(quote) + padding:
            break
    else:
        offset = context.index(quote)
    return context[:offset], context[offset + len(quote):]


def _same_attribution(source, document):
    # The local exercise format records only an authored text and its URN.
    # Its date label is descriptive; it cannot claim a web publisher.
    if source["url"].startswith("urn:synthetic-control:"):
        return (source["url"] == f"urn:synthetic-control:{source['id']}"
                and source.get("publisher") == "Synthetic control"
                and "publisher" not in document and "retrieved" not in document)
    return (document.get("publisher") == source.get("publisher")
            and document.get("retrieved") == source.get("retrieved_at"))


def web_sources(sources, passages):
    """Project the verified acquisition details for retained passages, once per source ID."""
    used = {p["source_id"] for p in passages}
    return {s["id"]: {k: s[k] for k in ("publisher", "url", "retrieved_at")}
            for s in sources if s["id"] in used and not s["url"].startswith("urn:synthetic-control:")}


def verify_snapshots(pack, store):
    documents = {}
    for path in store.glob("r*-*.json"):
        receipt = read(path)
        if receipt["action"] == "document" and "text" in receipt["result"]:
            document = receipt["result"]
            documents.setdefault((document["page"], document["sha256"]), []).append(document)
    texts = {}
    for source in index(pack["sources"]).values():
        raw_hash = source["raw_sha256"]
        records = documents.get((source["url"], raw_hash), ())
        raw = store / f"{raw_hash}.raw"
        matches = [r for r in records if hashlib.sha256(r["text"].encode()).hexdigest() == source["text_sha256"]]
        if not matches or not raw.is_file() or hashlib.sha256(raw.read_bytes()).hexdigest() != raw_hash:
            raise ValueError(f"{source['id']}: retrieved snapshot and extracted text do not bind")
        # A page may have been acquired more than once. Its publisher, date
        # and extracted text must come from the same retrieval.
        if not any(_same_attribution(source, r) for r in matches):
            raise ValueError(f"{source['id']}: publisher or retrieval date differs from the saved snapshot")
        texts[source["id"]] = matches[0]["text"]
    for passage in index(pack["passages"]).values():
        text = texts.get(passage["source_id"])
        start, end = (int(validate(PASSAGE["properties"][key], passage[key])) for key in ("start", "end"))
        if text is None or not start < end <= len(text) or text[start:end] != passage["quote"]:
            raise ValueError(f"{passage['id']}: quotation differs from the saved source snapshot")
        before, after = passage_neighbors(passage)
        left = start - len(before)
        if left < 0 or text[left:end + len(after)] != passage["context"]:
            raise ValueError(f"{passage['id']}: context differs from the saved source snapshot")


UNIT_SCALE = {"Wh": ("energy", 1), "kWh": ("energy", 1000), "MWh": ("energy", 10**6),
              "W": ("power", 1), "kW": ("power", 1000), "MW": ("power", 10**6)}
MEASURED_RATIO = r"(\d+(?:\.\d+)?)\s*(Wh|kWh|MWh|W|kW|MW)\s*[/÷]\s*(\d+(?:\.\d+)?)\s*(Wh|kWh|MWh|W|kW|MW)\b"


def stated_percentages(text):
    number = r"(\d+(?:\.\d+)?)"
    unit = r"(?:\s*(kWh|Wh|MWh|kW|MW|W)\b)?"
    formula = rf"(?<![\w.]){number}{unit}\s*[/÷]\s*{number}{unit}\s*\)?(?:\s*[*×]\s*100)?\s*=\s*{number}\s*%"
    from fractions import Fraction
    for match in re.finditer(formula, text):
        numerator, numerator_unit, denominator, denominator_unit, display = match.groups()
        first_type, first_scale = UNIT_SCALE.get(numerator_unit, (None, 1))
        second_type, second_scale = UNIT_SCALE.get(denominator_unit, (None, 1))
        second = Fraction(denominator) * second_scale
        value = Fraction(numerator) * first_scale * 100 / second if second and first_type == second_type else None
        yield {"text": match.group(), "calculated_percent": str(value) if value is not None else None,
               "valid": value == Fraction(display)}


def measured_values(text):
    from fractions import Fraction

    pattern = r"(?<![\d.])(\d+(?:\.\d+)?)\s*(kWh|MWh|Wh|kW|MW|W)\b"
    return {(Fraction(number), unit) for number, unit in re.findall(pattern, text)}


def cite_measured_values(text, evidence, *, available=None, role_check=False):
    """Narrow literal corroboration for quantities, independent of model approval."""
    actual = measured_values(text)
    supported = set().union(*(measured_values(source) for source in evidence))
    if missing := actual - supported:
        details = []
        for number, unit in sorted(missing):
            matches = [key for key, source in (available or {}).items() if (number, unit) in measured_values(source)]
            hint = f" (candidate origins: {', '.join(matches)})" if matches else ""
            details.append(f"{number} {unit}{hint}")
        raise ValueError("cited evidence does not contain " + ", ".join(details))
    if role_check:
        from .quantity_roles import verify_roles

        verify_roles(text, evidence)


def verify_teaching_order(ordered, facts):
    steps = index(ordered)
    if steps.keys() & facts.keys():
        raise ValueError("step and fact IDs must not collide")
    seen_steps, cited_facts = set(), set()
    for row in ordered:
        if set(row["requires"]) - (seen_steps | cited_facts):
            raise ValueError(f"{row['id']}: a prerequisite is missing or occurs later")
        if set(row["fact_ids"]) - facts.keys():
            raise ValueError(f"{row['id']}: an explanatory step cites an undefined fact")
        seen_steps.add(row["id"])
        cited_facts.update(row["fact_ids"])
    return steps


def equation_text(expression, result):
    """Preserve approximate magnitudes when displaying a verified derivation."""
    if "≈" in expression or result.strip().startswith("≈"):
        value = result.strip().removeprefix("≈").strip()
        if expression.partition("≈")[2].strip() == value:
            return expression
        return f"{expression} ≈ {value}"
    return f"{expression} = {result}"


def check_equation(expression, result, *, allow_powers=False):
    from .arithmetic import calculate, check_rounded_power
    from fractions import Fraction

    if allow_powers and ("≈" in expression or result.strip().startswith("≈")) and "=" not in expression:
        lhs, approximate, rhs = expression.partition("≈")
        if approximate:
            check_rounded_power(lhs, rhs)
        check_rounded_power(lhs, result)
        return lhs

    lhs, separator, rhs = expression.partition("=")
    def cancel_units(match):
        numerator, first_unit, denominator, second_unit = match.groups()
        first_kind, first_scale = UNIT_SCALE[first_unit]
        second_kind, second_scale = UNIT_SCALE[second_unit]
        if first_kind != second_kind:
            raise ValueError("an explicit ratio combines incompatible measurement dimensions")
        bottom = Fraction(denominator) * second_scale
        if not bottom:
            raise ValueError("a ratio cannot divide by zero")
        value = Fraction(numerator) * first_scale / bottom
        return f"({value.numerator}/{value.denominator})"

    value = calculate(re.sub(MEASURED_RATIO, cancel_units, lhs).strip(), allow_powers=allow_powers)
    try:
        equality = calculate(rhs.strip(), allow_powers=allow_powers) if separator else value
        reported = calculate(result.strip().removesuffix("%").strip(), allow_powers=allow_powers)
    except ValueError as error:
        raise ValueError(f"reported arithmetic is not exact: {error}; exact value is {value}") from error
    if equality != value or reported != value:
        raise ValueError(f"arithmetic expression, equality and reported result disagree; exact value is {value}")
    return lhs


def verify_prose_measurements(content, facts, origins, calculations, *, role_check=False):
    """A valid fact ledger alone cannot corroborate arbitrary prose numerals."""
    segments = [content["introduction"], *content["steps"], content["conclusion"],
                *content["terms"], *content["visible_relationships"], content["transfer"]]
    for section in segments:
        linked = {ref for key in section["fact_ids"] for ref in facts[key]["evidence_ids"]}
        operands = {origin for ref in linked for origin in calculations.get(ref, {}).get("operands", [ref])}
        text = " ".join(section.get(field, "") for field in
                        ("explanation", "definition", "description", "question", "answer", "reasoning"))
        try:
            cite_measured_values(text, [origins[key] for key in operands if key in origins],
                                 available=origins, role_check=role_check)
        except ValueError as error:
            label = section.get("id", section.get("term", "transfer"))
            raise ValueError(f"{label}: {error}") from error
        if any(not value["valid"] for value in stated_percentages(text)):
            raise ValueError(f"{section.get('id', 'exercise')}: unsupported ratio in the explanatory text")


def check_brief(request, pack, brief, *, role_check=False, mechanical_only=False):
    from fractions import Fraction

    validate(REQUEST, request)
    validate(WEB_EVIDENCE if mechanical_only else EVIDENCE, pack)
    validate(obj(**{**BRIEF["properties"], "content": WEB_BODY}) if mechanical_only else BRIEF, brief)
    if not (digest(request) == brief["request_sha256"] == pack["request_sha256"]
            and digest(pack) == brief["evidence_sha256"] and pack["material"] == request["material"]):
        raise ValueError("request, evidence and content revision do not bind")
    content = brief["content"]
    sources = index(pack["sources"])
    material, passages, calculations = index_evidence(pack["material"], pack["passages"], content["derivations"])
    for passage in passages.values():
        if (passage["source_id"] not in sources or passage["quote"] not in passage["context"]
                or passage["end"] - passage["start"] != len(passage["quote"])):
            raise ValueError(f"{passage['id']}: unbound passage")
    origins = {key: row["quote"] for key, row in passages.items()}
    origins.update({key: row["text"] for key, row in material.items()
                    if row["status"] in {"approved", "hypothetical"}})
    facts = index(content["facts"])
    arithmetic_errors = []
    for position, row in enumerate(calculations.values()):
        # The result is a magnitude in the calculation's output unit. A
        # trailing percent sign records that unit, never a modulo operator.
        try:
            if set(row["operands"]) - origins.keys():
                raise ValueError(f"{row['id']}: incorrect or unsupported derivation")
            lhs = check_equation(row["expression"], row["result"], allow_powers=mechanical_only)
        except ValueError as error:
            if not mechanical_only:
                raise
            arithmetic_errors.append(f"/derivations/{position} ({row['id']}): {error}")
            continue
        if mechanical_only:
            continue
        cite_measured_values(lhs, [origins[key] for key in row["operands"]], available=origins)
        # Source text may contain padded decimal numbers, e.g. bearings at 040°.
        # These are literals to compare, not Python expressions to parse.
        literal_numbers = lambda text: {Fraction(num) for num in re.findall(r"\d+(?:\.\d+)?", text)}
        operands = set().union(*(literal_numbers(origins[key]) for key in row["operands"]))
        expression = lhs.replace(" ", "")
        # Multiplying or dividing by a literal 100 is a percent conversion,
        # rather than another measurement to look up.
        expression = re.sub(r"\*100(?![\d.])", "", expression)
        if literal_numbers(expression) - operands:
            raise ValueError(f"{row['id']}: arithmetic introduces an uncited operand")
    if arithmetic_errors:
        raise ValueError("Use only a numeric expression and numeric result for each derivation. "
                         + "\n".join(arithmetic_errors))
    for row in facts.values():
        if set(row["evidence_ids"]) - (origins.keys() | calculations.keys()):
            raise ValueError(f"{row['id']}: unsupported evidence reference")
        for computation in stated_percentages(row["proposition"]):
            if not computation["valid"]:
                raise ValueError(f"{row['id']}: displayed arithmetic would be false: {computation['text']}")
        if mechanical_only:
            continue
        try:
            cite_measured_values(row["proposition"],
                                [origins[entry] for entry in row["evidence_ids"] if entry in origins],
                                available=origins, role_check=role_check)
        except ValueError as error:
            raise ValueError(f"{row['id']}: {error}") from error
    ordered = [content["introduction"], *content["steps"], content["conclusion"]]
    steps = verify_teaching_order(ordered, facts)
    for row in [*content["terms"], *content["visible_relationships"],
                *([content["transfer"]] if content["transfer"] is not None else [])]:
        if set(row["fact_ids"]) - facts.keys():
            raise ValueError("an explanatory step, term, visual, or transfer cites an undefined fact")
    if any(row["first_step"] not in steps for row in content["terms"]):
        raise ValueError("technical term does not name a first-use step")
    example = content["example"]
    if example is not None and (set(example["origin"]) - origins.keys() or set(example["steps"]) - steps.keys()):
        raise ValueError("worked example does not bind to real material and explanatory steps")
    if mechanical_only:
        return
    for term in content["terms"]:
        expression = r"\b" + re.escape(term["term"].casefold()) + r"\b"
        first = next((row["id"] for row in ordered
                      if re.search(expression, row["explanation"].casefold())), None)
        if first and first != term["first_step"]:
            raise ValueError(f"{term['term']}: first use is {first}, not {term['first_step']}")
    reject_echoed_transfer(request["question"], content["transfer"]["question"])
    if os.getenv("BRIEFGEN_VERIFY_LITERAL_TRANSFER") == "1":
        check_literal_transfer(content["transfer"]["question"])
    verify_prose_measurements(content, facts, origins, calculations, role_check=role_check)
    example_text = " ".join(example[key] for key in ("scenario", "assumptions", "result", "limits"))
    cite_measured_values(example_text, [origins[key] for key in example["origin"]],
                         available=origins, role_check=role_check)
