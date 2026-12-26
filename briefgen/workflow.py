"""Evaluate the request, research it live, then develop and verify the explanation."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

from .arithmetic import ROUNDED_DECIMAL
from .contracts import (ASSIGNMENT, BODY, CONCISE_CRITIQUE, CRITIQUE, DERIVATION, EVIDENCE, EXCERPT_PADDING, ID,
                        REQUEST, TEXT, available_ids, calculation_slots, check_brief, check_literal_transfer, choices,
                        cite_measured_values, digest, equation_text, index, index_evidence, measured_values, obj,
                        read, reject_echoed_transfer, request_input, save, seq, stated_percentages, validate,
                        verify_snapshots, web_sources)
from .repair_budget import repair_limit
from .runtime import Calls

SKILLS = Path(__file__).resolve().parents[1] / "skills"
SELECT = obj(open=seq(ID, 0, 5), followup=seq(TEXT, 0, 2))
EXTRACT = obj(excerpts=seq(obj(quote=TEXT, requirements=seq(ID, 1, 7)), 0, 6))
SELECT_PASSAGES = obj(excerpts=seq(obj(id=ID, requirements=seq(ID, 1, 7)), 0, 6))


class Stop(ValueError):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status


def missing_decision(request):
    audience = request["audience"].strip().casefold().rstrip(".")
    prior = request["prior"].strip().casefold().rstrip(".")
    objective = request["objective"].strip().casefold().rstrip(".")
    if audience in {"everyone", "anyone", "unknown", "tbd"} and prior in {"unknown", "tbd", "not sure"}:
        return "Who is watching, and what do they already know about this topic?"
    if re.fullmatch(r"(?:learn|talk|teach) about [\w -]+", objective) and len(objective.split()) <= 6:
        return "What should a viewer be able to explain, distinguish or do after the lesson?"
    return None


def decide(out, phase, version, status, **details):
    path = out / f"{phase}-{version:02d}-decision.json"
    value = {"schema_version": "Decision/1", "phase": phase, "status": status, **details}
    if path.exists() and read(path) != value:
        raise ValueError(f"{path.name}: decision changed")
    save(path, value)


def broker(action, argument, store):
    if location := os.getenv("BRIEFGEN_BROKER_SOCKET"):
        from .broker import client
        try:
            return client(location, action, argument, store)
        except (OSError, ValueError):
            return {"error": "broker_unavailable", "requests": 0}
    command = [sys.executable, "-B", "-m", "briefgen.fetch", action, argument, str(store)]
    # An explicit launcher can place the broker outside the workers' network namespace.
    if launcher := os.getenv("BRIEFGEN_BROKER"):
        command = [launcher, action, argument, str(store)]
    try:
        response = subprocess.run(command, check=True, capture_output=True, text=True, timeout=45)
        return json.loads(response.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"error": "broker_unavailable", "requests": 0}


def confirm_live(out):
    """A resumed evidence cache cannot satisfy the live-network prerequisite."""
    folder = out / "retrieval"
    accepted = [row for path in sorted(folder.glob("r*-*.json"))
                if "error" not in (row := read(path))["result"]]
    for kind, matches in (("search", [x for x in accepted if x["action"] != "document"]),
                          ("document", [x for x in accepted if x["action"] == "document"])):
        for row in matches[:3]:
            result = broker(row["action"], row["input"], folder)
            if "error" not in result:
                save(out / f"live-resume-{kind}.json", {"action": row["action"], "input": row["input"],
                                                       "requests": result["requests"]})
                break
        else:
            if kind == "search" or matches:
                raise Stop("research_unavailable", f"Cached research cannot replace a live {kind} on resume.")


def repair_prose(args, handoff, request_sha):
    """Repair cited prose without modifying supporting evidence or unrelated fields."""
    prior = Path(handoff["research_directory"])
    terminal = read(prior / "terminal.json")
    bundle = read(prior / "bundle.json")
    if (terminal["status"] != "accepted" or terminal["request_sha256"] != request_sha
            or terminal["bundle_sha256"] != digest(bundle) or digest(bundle) != handoff["bundle_sha256"]):
        raise ValueError("repair handoff does not identify the accepted research artifact")
    request, evidence, brief = bundle["request"], bundle["evidence"], bundle["brief"]
    verify_snapshots(evidence, prior / "retrieval")
    content = brief["content"]
    fields = {step["id"]: (step, "explanation")
              for step in [content["introduction"], *content["steps"], content["conclusion"]]}
    fields.update({
        "example/result": (content["example"], "result"),
        "transfer/answer": (content["transfer"], "answer"),
        "transfer/reasoning": (content["transfer"], "reasoning"),
    })
    targets = list(dict.fromkeys(item["location"] for item in handoff["findings"]))
    if (not targets or set(targets) - fields.keys()
            or any(item["kind"] != "missing_step" for item in handoff["findings"])):
        raise Stop("withheld", "This repair requires a confirmed missing step with an exact prose location.")
    call = Calls(args.out, args.runtime, args.weights, args.lease)
    repair = call("owner-prose-repair", SKILLS / "synthesize/owner-prose-repair.md",
                  {"request": request, "content": content, "passages": evidence["passages"],
                   "findings": handoff["findings"], "editable_fields": targets},
                  obj(replacements=seq(obj(id=choices(*targets), explanation=TEXT), len(targets), len(targets))),
                  1200)
    if set(targets) != {row["id"] for row in repair["replacements"]}:
        raise ValueError("owner did not replace each cited explanation exactly once")
    for row in repair["replacements"]:
        record, field = fields[row["id"]]
        if row["explanation"] == record[field]:
            raise ValueError("owner repeated an unchanged field")
        record[field] = row["explanation"]
    role_check = os.getenv("BRIEFGEN_SYNTHESIS_SKILL") in {"v17", "v18", "v19", "v20"}
    brief["revision"] += 1
    check_brief(request, evidence, brief, role_check=role_check)
    reviewer = os.getenv("BRIEFGEN_REVIEW_SKILL", "v2")
    if reviewer not in {"v1", "v2", "v3", "v4"}:
        raise ValueError("unknown brief reviewer version")
    review = call("owner-prose-review", SKILLS / "synthesize" / reviewer / "review.md",
                  {"request": request, "requirements": bundle["assignment"]["requirements"],
                   "passages": evidence["passages"], "sources": evidence["sources"],
                   "candidate": content, "findings_to_resolve": []},
                  CONCISE_CRITIQUE if reviewer in {"v3", "v4"} else CRITIQUE, 1500)
    save(args.out / "owner-repair-decision.json",
         {"rejected_bundle_sha256": handoff["bundle_sha256"], "candidate_bundle_sha256": digest(bundle),
          "evidence_sha256": digest(evidence), "changed_fields": targets, "findings": review["findings"]})
    if review["findings"]:
        raise Stop("withheld", "The repaired brief did not pass independent verification.")
    return bundle


def candidate_passages(text, assignment, *, diversify=False, preserve_conditions=False):
    question = " ".join([*assignment["searches"], *(row["question"] for row in assignment["requirements"])])
    stop = {"with", "where", "would", "which", "what", "does", "that", "from", "when", "case", "example"}

    def tokens(value):
        return set(re.findall(r"[a-z]{4,}", value.casefold())) - stop

    wanted = tokens(question)
    candidates = []
    lines = list(re.finditer(r"^[ \t]*\S[^\n]*", text, re.M))
    for i, line in enumerate(lines):
        start = line.start()
        end = min(lines[min(i+3, len(lines)-1)].end(), start+540)
        quote = text[start:end].strip()
        offset = text.find(quote, start, end)
        if len(quote.split()) < 6 or not (hits := wanted & tokens(quote)):
            continue
        signal = re.search(r"\b(?:is defined|is the ratio|measured|experiment|because|blocked|results?)\b",
                           quote, re.I)
        score = (len(hits) + (2 if signal else 0)) / (1 + quote.count("...") + len(quote)/700)
        candidates.append((score, offset, quote))
    if diversify:
        # Sentence boundaries recover proofs embedded halfway into a long
        # paragraph, where a window starting at a line boundary can miss them.
        for match in re.finditer(r"(?<=[.!?])\s+(?=[A-Z])", text):
            start = match.end()
            quote = text[start:start+440].rstrip()
            if len(quote.split()) < 12 or not (hits := wanted & tokens(quote)):
                continue
            reason = re.search(r"\b(?:because|only|allows?|prevent[s]?|blocks?|ratio|therefore|while)\b", quote, re.I)
            score = (len(hits) + (2 if reason else 0)) / (1 + quote.count("...") + len(quote)/700)
            candidates.append((score, start, quote))
    if preserve_conditions:
        for i, line in enumerate(lines):
            if not re.search(r"\b(?:unless|except|only if|provided that)\b", line[0], re.IGNORECASE):
                continue
            start = lines[max(0, i-9)].start()
            end = lines[min(i+7, len(lines)-1)].end()
            quote = text[start:end].strip()
            if len(quote) > 700 or len(quote.split()) < 12 or not (hits := wanted & tokens(quote)):
                continue
            score = (len(hits) + 4) / (1 + len(quote)/700)
            candidates.append((score, text.find(quote, start, end), quote))
    best = []
    for row in sorted(candidates, reverse=True):
        _, offset, quote = row
        if any(abs(offset - previous[1]) < min(len(quote), len(previous[2])) * .75 for previous in best):
            continue
        best.append(row)
        if len(best) == 14:
            break
    return [{"id": f"excerpt-{i}", "quote": excerpt, "offset": offset}
            for i, (_, offset, excerpt) in enumerate(best, 1)]


def add_passage(passages, source_id, text, start, quote, applies, requirements, *, reserved=()):
    if (start < 0 or len(quote.split()) < 6 or set(applies) - requirements.keys()
            or any(p["quote"] == quote for p in passages)):
        return
    end = start + len(quote)
    key = next(available_ids("passage", index(passages).keys() | set(reserved)))
    passages.append({"id": key, "source_id": source_id,
                     "quote": quote, "start": start, "end": end,
                     "context": text[max(0, start-EXCERPT_PADDING):end+EXCERPT_PADDING], "requirements": applies})


def relevant_link(url, queries):
    path = urlsplit(url).path.casefold()
    lead = set(re.findall(r"[a-z]{4,}", path))
    sought = set(re.findall(r"[a-z]{4,}", " ".join(queries).casefold()))
    return len(lead & sought) >= 2


def readable_brief(out, request, pack, content, *, local_claims=None, packet_evidence=False):
    caller, passages, calculations = index_evidence(pack["material"], pack["passages"], content["derivations"])
    sources = index(pack["sources"])
    facts = index(content["facts"])
    records = web_sources(pack["sources"], pack["passages"]) if packet_evidence else {}
    if packet_evidence:
        if local_claims:
            raise ValueError("cannot display draft pointers as verified citations")
        caller = {k: v for k, v in caller.items() if v["status"] in {"approved", "hypothetical"}}
    evidence = {**passages, **caller, **calculations}
    lines = [f"# {request['question']}", f"Audience: {request['audience']}", ""]
    for step in [content["introduction"], *content["steps"], content["conclusion"]]:
        lines.extend([f"## {step['id']}", step["explanation"], ""])
        if not packet_evidence:
            refs = ", ".join(f"{key} → {', '.join(facts[key]['evidence_ids'])}" for key in step["fact_ids"])
            lines.extend([f"Evidence: {refs}", ""])
    example = content["example"]
    if example is not None:
        lines.extend(["## Worked example", example["scenario"], example["assumptions"], example["result"],
                      example["limits"]])
        if not packet_evidence:
            lines.append(f"Origin: {', '.join(example['origin'])}")
        lines.append("")
    if content["terms"]:
        lines.append("## Terms")
        lines.extend(f"- **{row['term']}** ({row['first_step']}): {row['definition']}" for row in content["terms"])
    transfer = content["transfer"]
    if transfer is not None:
        lines.extend(["", "## Transfer", transfer["question"], transfer["answer"], transfer["reasoning"]])
    if local_claims:
        lines.extend(["", "## Additional citations for individual statements", ""])
        for loc, record in local_claims.items():
            references = ", ".join(f"`{key}`" for key in record["added_sources"])
            lines.append(f"- `{loc}`: {record['text']} — {references}")
    lines.extend(["", "## Source and calculation key"])
    if packet_evidence:
        lines.extend(["", "These records accompany the whole lesson. Hypothetical inputs apply only to the "
                      "stated examples.", ""])
    for key, item in evidence.items():
        if "source_id" in item:
            source = sources[item["source_id"]]
            quote = " ".join(item["quote"].split())
            date = f" (retrieved {source['retrieved_at']})" if source["id"] in records else ""
            lines.append(f"- `{key}`: [{source['publisher']}]({source['url']}){date} — {quote}")
        elif "status" in item:
            lines.append(f"- `{key}`: caller material ({item['status']}) — {item['text']}")
        else:
            lines.append(f"- `{key}`: `{equation_text(item['expression'], item['result'])}` "
                         f"from {', '.join(item['operands'])}")
    (out / "explanation.md").write_text("\n".join(lines) + "\n")


def bound_content_schema(packet):
    """Offer the author only exact citation IDs; future calculations have reserved IDs."""
    from copy import deepcopy

    schema = deepcopy(BODY)
    fields = schema["properties"]
    sources = [item["id"] for item in packet["passages"]]
    sources.extend(row["id"] for row in packet["request"]["material"]
                   if row["status"] in {"approved", "hypothetical"})
    calculations = calculation_slots(packet)
    fact = fields["facts"]["items"]["properties"]
    fact["evidence_ids"] = seq(choices(*sources, *calculations), 1)
    fact["requirements"] = seq(choices(*(row["id"] for row in packet["requirements"])), 1)
    fields["example"]["properties"]["origin"] = seq(choices(*sources), 1)
    derivation = fields["derivations"]["items"]["properties"]
    derivation["id"] = choices(*calculations)
    derivation["operands"] = seq(choices(*sources), 1)
    for field in ("expression", "result"):
        derivation[field] = {"type": "string", "minLength": 1, "maxLength": 64,
                             "pattern": (r"^[0-9+*/ .()\-]+%?$" if field == "result"
                                         else r"^[0-9+*/÷ .()=WhkM\-]+$")}
    return schema


def numbered_content_schema(packet, *, web=False):
    schema = bound_content_schema(packet)
    number = {"type": "integer", "minimum": 0, "maximum": 10}
    fields = schema["properties"]
    step = obj(explanation=TEXT, fact_ids=seq(ID, 1), requires_steps=seq(number))
    fields["introduction"] = obj(explanation=TEXT, fact_ids=seq(ID, 1))
    fields["steps"] = seq(step, 1, 9)
    fields["conclusion"] = step
    fields["terms"]["items"]["properties"]["first_step"] = number
    fields["example"]["properties"]["steps"] = seq(number, 1)
    if web:
        derivation_fields = fields["derivations"]["items"]["properties"]
        derivation_fields["expression"]["pattern"] = r"^[0-9+*/^×÷ .()=WhkM\-]+$"
        derivation_fields["result"]["pattern"] = rf"^(?:[0-9+*/ .()\-]+%?|\s*≈\s*{ROUNDED_DECIMAL}\s*)$"
        for name in ("steps", "terms", "visible_relationships"):
            fields[name]["minItems"] = 0
        if not packet["passages"] and not any(row["status"] in {"approved", "hypothetical"}
                                              for row in packet["request"]["material"]):
            fields["example"] = {"type": "null"}
            fields["facts"]["items"]["properties"]["evidence_ids"] = seq(ID, 0, 0)
            fields["derivations"] = seq(DERIVATION, 0, 0)
        else:
            fields["example"] = {"anyOf": [fields["example"], {"type": "null"}]}
        fields["transfer"] = {"anyOf": [fields["transfer"], {"type": "null"}]}
    return schema


def numbered_content(content, *, mechanical_only=False):
    chain = [content["introduction"], *content["steps"], content["conclusion"]]
    ids = ["intro", *(f"step-{i}" for i in range(1, len(chain)-1)), "conclusion"]

    def name(ordinal):
        # JSON Schema also accepts integer-valued numbers written as e.g. 1.0.
        if isinstance(ordinal, float) and ordinal.is_integer():
            ordinal = int(ordinal)
        if type(ordinal) is not int or not 0 <= ordinal < len(ids):
            raise ValueError(f"step number {ordinal} is not in the explanation")
        return ids[ordinal]

    ordered = [{"id": ids[i], "explanation": step["explanation"], "fact_ids": step["fact_ids"],
                "requires": [name(n) for n in step.get("requires_steps", [])]}
               for i, step in enumerate(chain)]
    terms = []
    for term in content["terms"]:
        literal = re.compile(r"(?<!\w)" + re.escape(term.get("term", "")) + r"(?!\w)", re.I)
        actual = next((step["id"] for step in ordered if term.get("term") and literal.search(step["explanation"])), None)
        terms.append({**term, "first_step": name(term["first_step"]) if mechanical_only
                     else actual or name(term["first_step"])})
    return {**content, "introduction": ordered[0], "steps": ordered[1:-1], "conclusion": ordered[-1],
            "terms": terms,
            "example": ({**content["example"], "steps": [name(n) for n in content["example"]["steps"]]}
                        if content["example"] is not None else None)}


def repair_measurement_refs(content, packet, call, revision, *, pairwise=False, scoped=False):
    """Ask only for citation changes, then leave semantic verification to the critic."""
    candidates = {row["id"]: {"text": row["quote"], "status": "retrieved"}
                  for row in packet["passages"]}
    candidates.update({row["id"]: {"text": row["text"], "status": row["status"]}
                       for row in packet["request"]["material"]
                       if row["status"] in {"approved", "hypothetical"}})
    quantities = {key: measured_values(row["text"]) for key, row in candidates.items()}
    affected, fields = {}, {}
    for fact in content["facts"]:
        supported = set().union(*(quantities.get(key, set()) for key in fact["evidence_ids"]))
        missing = measured_values(fact["proposition"]) - supported
        if not missing:
            continue
        eligible = [key for key, values in quantities.items() if values & missing]
        if not missing <= set().union(*(quantities[key] for key in eligible)):
            continue
        affected[fact["id"]] = {"claim": fact["proposition"], "scope": fact["scope"],
                                "candidates": {key: candidates[key] for key in eligible}}
        fields[fact["id"]] = seq(choices(*eligible), 0, min(4, len(eligible)))
    if not fields:
        return content
    if pairwise:
        verdict = choices("matching_measurement", "different_or_uncertain")
        required = {key: obj(**dict.fromkeys(row["candidates"], verdict)) for key, row in affected.items()}
        skill = "v17" if scoped else "v8"
        checked = call(f"measurement-citations-{revision:02d}", SKILLS / f"synthesize/{skill}/citations.md",
                       affected, obj(**required), 900)
        fixes = {key: [source for source, decision in decisions.items() if decision == "matching_measurement"]
                 for key, decisions in checked.items()}
    else:
        fixes = call(f"measurement-citations-{revision:02d}", SKILLS / "synthesize/v6/citations.md",
                     affected, obj(**fields), 600)
    return {**content, "facts": [
        {**row, "evidence_ids": list(dict.fromkeys([*row["evidence_ids"], *fixes.get(row["id"], [])]))}
        for row in content["facts"]]}


def repair_transfer_question(content, packet, call, revision, *,
                             focused=False, bind_case=False, isolate=False, require_case_fact=False,
                             retain_caller_case=False, repair_dir=None):
    request = packet["request"]
    material = {item["id"]: item for item in request["material"]
                if item["status"] in {"approved", "hypothetical"}}
    required_case = None
    if bind_case and material:
        fields = {"changed_case_id": choices(None, *material)}
        details = {"objective": request.get("objective"), "material": list(material.values())}
        version = "v11"
        if retain_caller_case:
            version = "v14"
            details["requirements"] = packet["requirements"]
            fields["requirement_id"] = choices(None, *index(packet["requirements"]))
        selection = call(f"transfer-case-{revision:02d}", SKILLS / f"synthesize/{version}/identify-case.md",
                         details, obj(**fields), 200)
        required_case = material.get(selection["changed_case_id"])
    facts, calculations = index(content["facts"]), index(content["derivations"])

    def cited_origins(exercise):
        used = {key for fact in exercise["fact_ids"] for key in facts[fact]["evidence_ids"]}
        return {source for key in used for source in calculations.get(key, {}).get("operands", [key])}

    def matches_case(exercise):
        if not required_case:
            return True
        if set(exercise["fact_ids"]) - facts.keys():
            return False
        return (required_case["id"] in cited_origins(exercise)
                and measured_values(required_case["text"]) <= measured_values(exercise["question"]))

    if retain_caller_case and required_case and not any(
            required_case["id"] in cited_origins({"fact_ids": [key]}) for key in facts):
        requirement = selection["requirement_id"]
        if requirement is None or len(facts) >= 14:
            raise ValueError("could not place the caller's changed case in the approved fact ledger")
        taken = set(facts) | set(calculations) | set(material) | {p["id"] for p in packet["passages"]}
        fact_id = next(f"transfer-givens-{n}" for n in range(1, len(taken)+2)
                       if f"transfer-givens-{n}" not in taken)
        fact = {"id": fact_id, "proposition": required_case["text"], "evidence_ids": [required_case["id"]],
                "scope": f"Verbatim caller-supplied {required_case['status']} changed case",
                "requirements": [requirement]}
        content = {**content, "facts": [*content["facts"], fact]}
        facts[fact_id] = fact

    problem = None
    literal = os.getenv("BRIEFGEN_VERIFY_LITERAL_TRANSFER") == "1"
    try:
        reject_echoed_transfer(request["question"], content["transfer"]["question"])
        if literal:
            check_literal_transfer(content["transfer"]["question"])
    except ValueError as error:
        problem = str(error)
    else:
        if matches_case(content["transfer"]):
            return content
    if literal and repair_dir is not None and (ledger := os.getenv("BRIEFGEN_REPAIR_LEDGER")):
        from .repair_budget import claim

        if claim(Path(ledger), str(repair_dir.resolve()), "transfer", revision) is None:
            raise Stop("repair_budget_exhausted", "The job has used all three content repairs.")
    fields = BODY["properties"]["transfer"]["properties"]
    schema = obj(**{**fields, "fact_ids": seq(choices(*facts), 1)})
    if focused:
        for key, cap in {"question": 260, "answer": 120, "reasoning": 250}.items():
            schema["properties"][key] = {**fields[key], "maxLength": cap}
    skill = "v10" if focused else "v9"
    if isolate and required_case:
        givens = required_case["text"]
        amounts = measured_values(givens)
        eligible = [row for row in facts.values() if measured_values(row["proposition"]) <= amounts]
        schema["properties"]["fact_ids"] = seq(choices(*(row["id"] for row in eligible)), 1)
        version = "v13" if require_case_fact else "v12"
        if require_case_fact:
            case_facts = [row["id"] for row in eligible
                          if required_case["id"] in cited_origins({"fact_ids": [row["id"]]})]
            if not case_facts:
                raise ValueError(f"no approved fact binds to the designated transfer case {required_case['id']}")
            schema = obj(**schema["properties"], case_fact_id=choices(*case_facts))
        response = call(f"transfer-repair-{revision:02d}", SKILLS / f"synthesize/{version}/transfer.md",
                        {"givens": givens, "facts": eligible,
                         "derivations": [row for row in calculations.values()
                                         if set(row["operands"]) == {required_case["id"]}]},
                        schema, 650)
        if require_case_fact:
            case_fact = response.pop("case_fact_id")
            response["fact_ids"] = list(dict.fromkeys([case_fact, *response["fact_ids"]]))
        replacement = {**response, "question": f"{givens} {response['question']}"}
    else:
        replacement = call(f"transfer-repair-{revision:02d}", SKILLS / f"synthesize/{skill}/transfer.md",
                           {"request": request, "facts": content["facts"],
                            "derivations": content["derivations"], "previous": content["transfer"],
                            **({"validation_failure": problem} if literal and problem else {}),
                            **({"required_changed_case": required_case} if required_case else {})}, schema, 650)
    if literal:
        check_literal_transfer(replacement["question"])
    if not matches_case(replacement):
        raise ValueError(f"transfer question must give the stated quantities from {required_case['id']}")
    provenance = {row["id"]: row["quote"] for row in packet["passages"]}
    provenance.update({key: row["text"] for key, row in material.items()})
    combined = " ".join(replacement[key] for key in ("question", "answer", "reasoning"))
    cite_measured_values(combined, [provenance[key] for key in cited_origins(replacement) if key in provenance])
    calculated = list(stated_percentages(combined))
    if any(not calc["valid"] for calc in calculated):
        raise ValueError("the proposed transfer repair contains an incorrect percentage")
    if require_case_fact and calculated and not re.search(r"\d\s*(?:%|percent\b)", replacement["answer"]):
        raise ValueError("the transfer answer must explicitly state the percentage unit")
    return {**content, "transfer": replacement}


def repair_explanation_refs(content, packet, call, revision):
    material = {row["id"]: row for row in packet["request"]["material"]
                if row["status"] in {"approved", "hypothetical"}}
    origins = {row["id"]: row["quote"] for row in packet["passages"]}
    origins.update({key: row["text"] for key, row in material.items()})
    facts = index(content["facts"])
    derivations = index(content["derivations"])
    example = content["example"]
    example_prose = " ".join(example[key] for key in ("scenario", "assumptions", "result", "limits"))
    candidate_example = {"facts": [{"id": "worked-example", "proposition": example_prose,
                                   "scope": "Worked example; preserve stated conditions and caller status",
                                   "evidence_ids": example["origin"]}]}

    def example_call(name, skill, data, schema, tokens):
        return call(f"example-{name}", skill, data, schema, tokens)

    corrected_example = repair_measurement_refs(candidate_example, packet, example_call, revision, pairwise=True)
    example = {**example, "origin": corrected_example["facts"][0]["evidence_ids"]}
    ordered = [content["introduction"], *content["steps"], content["conclusion"]]
    example_steps = set(content["example"]["steps"])
    requirements = list(dict.fromkeys(
        req for step in ordered if step["id"] in example_steps
        for fact_id in step["fact_ids"] if fact_id in facts for req in facts[fact_id]["requirements"]))

    def fact_values(fact):
        return set().union(*(measured_values(origins[key]) for ref in fact["evidence_ids"]
                            for key in derivations.get(ref, {}).get("operands", [ref]) if key in origins))

    for key in example["origin"]:
        earlier = set().union(*(fact_values(fact) for fact in facts.values()))
        if key not in material or not measured_values(origins[key])-earlier:
            continue
        if not requirements or len(facts) >= 14:
            raise ValueError(f"cannot retain the measurements of worked example {key}")
        taken = facts.keys() | derivations.keys() | origins.keys() | {step["id"] for step in ordered}
        label = next(f"example-givens-{n}" for n in range(1, len(taken)+2) if f"example-givens-{n}" not in taken)
        facts[label] = {"id": label, "proposition": origins[key], "evidence_ids": [key],
                        "scope": f"Verbatim caller-supplied {material[key]['status']} worked example",
                        "requirements": requirements}
    candidates = {key: fact_values(fact) for key, fact in facts.items()}
    needs = {}
    for step in ordered:
        current = set().union(*(candidates.get(key, set()) for key in step["fact_ids"]))
        missing = measured_values(step["explanation"])-current
        eligible = {key: facts[key]["proposition"] for key, values in candidates.items() if values & missing}
        if eligible and missing <= set().union(*(candidates[key] for key in eligible)):
            needs[step["id"]] = {"text": step["explanation"], "candidate_facts": eligible}
    if needs:
        verdict = choices("supports_measurement", "different_or_uncertain")
        shape = obj(**{key: obj(**dict.fromkeys(row["candidate_facts"], verdict)) for key, row in needs.items()})
        checked = call(f"prose-citations-{revision:02d}", SKILLS / "synthesize/v15/prose-citations.md",
                       needs, shape, 750)
    else:
        checked = {}
    updated = [{**step, "fact_ids": list(dict.fromkeys([
        *step["fact_ids"], *(key for key, decision in checked.get(step["id"], {}).items()
                            if decision == "supports_measurement")]))} for step in ordered]
    return {**content, "example": example, "facts": list(facts.values()), "introduction": updated[0],
            "steps": updated[1:-1], "conclusion": updated[-1]}


def retain_referenced_caller_facts(content, prior, request, requirements):
    """Restore only exact caller facts materialized by an earlier local repair."""
    known = index(content["facts"])
    material = {row["id"]: row for row in request["material"]
                if row["status"] in {"approved", "hypothetical"}}
    leaves = [content["introduction"], *content["steps"], content["conclusion"],
              *content["terms"], *content["visible_relationships"], content["transfer"]]
    referenced = {key for row in leaves for key in row["fact_ids"]} - known.keys()
    allowed = index(requirements)
    retained = []
    for row in prior["facts"]:
        if row["id"] not in referenced or not re.fullmatch(r"(?:example|transfer)-givens-\d+", row["id"]):
            continue
        origins = row["evidence_ids"]
        if len(origins) != 1 or origins[0] not in material:
            continue
        caller = material[origins[0]]
        if (row["proposition"] == caller["text"] and not (set(row["requirements"]) - allowed.keys())
                and row["scope"] in {f"Verbatim caller-supplied {caller['status']} {kind}"
                                     for kind in ("worked example", "changed case")}):
            retained.append(row)
    return {**content, "facts": [*content["facts"], *retained]}


def match_query_phrases(candidates, searches, publisher_urls):
    """Rank publisher leads by actual query phrases, leaving weak matches to the existing policy."""
    common = set("about can from how what when which why with effect example video information".split())

    def phrases(text):
        words = [word.removesuffix("s") for word in re.findall(r"[a-z]{3,}", text.casefold()) if word not in common]
        return set(words), set(zip(words, words[1:]))

    queries = [phrases(query) for query in searches]
    ranked = []
    for key, row in candidates.items():
        if row["url"] not in publisher_urls:
            continue
        slug = urlsplit(row["url"]).path.rstrip("/").rsplit("/", 1)[-1]
        terms, pairs = phrases(row["title"] + " " + slug)
        for query_terms, query_pairs in queries:
            if count := len(pairs & query_pairs):
                score = (8 * count + len(terms & query_terms)) / max(1, len(terms))**.4
                ranked.append((score, key))
    return list(dict.fromkeys(key for _, key in sorted(ranked, reverse=True)))


def research(out, call, request, assignment, revision, feedback=()):
    responses = out / "retrieval"
    responses.mkdir(exist_ok=True)
    events = []

    def live(action, input_):
        path = responses / f"r{revision}-{len(events)+1:02d}.json"
        if path.exists():
            prior = read(path)
            if (prior["action"], prior["input"]) != (action, input_):
                raise ValueError("research checkpoint query changed")
            result = prior["result"]
        else:
            result = broker(action, input_, responses)
            save(path, {"action": action, "input": input_, "result": result})
        events.append({"receipt": path.name, "action": action, "error": result.get("error")})
        return result

    sources, passages, options, opened = [], [], {}, set()
    reserved = index(request["material"])
    native_urls = set()
    indexed_urls = set()
    allowed = json.loads(os.getenv("DAILY_PUBLISHERS", "{}"))
    for item in request["material"]:
        if item["status"] == "lead":
            for url in re.findall(r"https://[^\s<>\])]+", item["text"]):
                if urlsplit(url).hostname in allowed:
                    options.setdefault(url, {"id": f"candidate-{len(options)+1}", "url": url,
                                             "title": "Caller-supplied lead"})
    requirements = index(assignment["requirements"])
    queries = assignment["searches"][:4]
    healthy_search = False
    used_fallback = False
    native_catalogues = json.loads(os.getenv("BRIEFGEN_NATIVE_PUBLISHERS", "{}"))
    for turn in range(2):
        lookups = [("publisher-native", query) for query in queries] if native_catalogues else []
        if queries:
            lookups.append(("publisher-index", " ".join(queries)))
        lookups.extend((provider, query) for query in queries for provider in ("wikimedia", "crossref", "brave"))
        for provider, query in lookups:
            result = live(provider, query)
            healthy_search |= "error" not in result
            for page in result.get("pages", []):
                options.setdefault(page["url"], {"id": f"candidate-{len(options)+1}", **page})
                if provider == "publisher-native":
                    native_urls.add(page["url"])
                if provider == "publisher-index":
                    indexed_urls.add(page["url"])
        if not healthy_search:
            raise Stop("research_unavailable", "No configured discovery provider completed a live search.")
        leads = [v for k, v in options.items() if k not in opened][:27]
        if not leads:
            break
        selection = call(f"research-{revision}-{turn}-select", SKILLS / "research/v1/select.md",
                         {"requirements": assignment["requirements"], "found": leads,
                          "covered": sorted({r for p in passages for r in p["requirements"]}),
                          "review_findings": list(feedback)}, SELECT, 700)
        candidate = index(leads)
        selected = [key for key in dict.fromkeys(selection["open"]) if key in candidate]
        if not selected and not selection["followup"] and not used_fallback:
            sample_native = native_urls and os.getenv("BRIEFGEN_NATIVE_SAMPLE_ON_EMPTY") == "1"
            ranked = False
            if native_catalogues.get("rank_sample"):
                ranks = match_query_phrases(candidate, assignment["searches"], native_urls | indexed_urls)
                if ranks:
                    selected = ranks[:4]
                    ranked = True
            if not selected and sample_native:
                selected = [key for key, lead in candidate.items() if lead["url"] in native_urls][:4]
            elif not selected and os.getenv("BRIEFGEN_OPEN_ON_EMPTY") == "1":
                selected = list(candidate)[:2]
            if selected:
                used_fallback = True
                save(out / f"research-{revision}-{turn}-fallback.json",
                     {"reason": "empty selection and no follow-up", "opened_candidates": selected,
                      **({"mode": "query-phrase-sample"} if ranked else
                         {"mode": "publisher-native-sample"} if sample_native else {})})
        for key in selected:
            url = candidate[key]["url"]
            opened.add(url)
            result = live("document", url)
            if "error" in result:
                continue
            source_id = f"source-{len(sources)+1}"
            text = result["text"]
            sources.append({"id": source_id, "url": result["page"], "publisher": result["publisher"],
                            "retrieved_at": result["retrieved"], "raw_sha256": result["sha256"],
                            "text_sha256": hashlib.sha256(text.encode()).hexdigest()})
            for ref in result.get("links", []):
                if relevant_link(ref, assignment["searches"]):
                    options.setdefault(ref, {"id": f"candidate-{len(options)+1}",
                                             "url": ref, "title": f"Link from {urlsplit(url).hostname}"})
            passage_version = os.getenv("BRIEFGEN_PASSAGE_SKILL", "v1")
            if passage_version in {"v2", "v3", "v4"}:
                candidates = index(candidate_passages(
                    text, assignment, diversify=passage_version == "v4",
                    preserve_conditions=os.getenv("BRIEFGEN_PRESERVE_PASSAGE_CONDITIONS") == "1"))
                if not candidates:
                    continue
                extracted = call(f"research-{revision}-{source_id}-select-passages",
                                  SKILLS / f"research/{'v3' if passage_version == 'v4' else passage_version}/select-passages.md",
                                 {"requirements": assignment["requirements"], "publisher": result["publisher"],
                                  "candidates": [{"id": item["id"], "quote": item["quote"]}
                                                 for item in candidates.values()]}, SELECT_PASSAGES, 1100)
                for row in extracted["excerpts"]:
                    selected = candidates.get(row["id"])
                    if selected is not None:
                        add_passage(passages, source_id, text, selected["offset"], selected["quote"],
                                    row["requirements"], requirements, reserved=reserved)
                    if len(passages) == 14:
                        break
                if len(passages) == 14:
                    break
                continue
            for start in range(0, min(len(text), 22000), 5500):
                chunk = text[max(0, start-180):start+5500]
                extracted = call(f"research-{revision}-{source_id}-{start}", SKILLS / "research/v1/extract.md",
                                 {"requirements": assignment["requirements"],
                                  "publisher": result["publisher"], "document": chunk}, EXTRACT, 1200)
                for row in extracted["excerpts"]:
                    quote = row["quote"].strip()
                    offset = text.find(quote, max(0, start-180), start+5500)
                    add_passage(passages, source_id, text, offset, quote, row["requirements"], requirements,
                                reserved=reserved)
                    if len(passages) == 14:
                        break
                if len(passages) == 14:
                    break
            if len(passages) == 14:
                break
        if len(passages) == 14:
            break
        queries = selection["followup"]
    if not sources:
        status = "research_unavailable" if opened else "insufficient_evidence"
        raise Stop(status, "No underlying publisher document was retrieved; inspect discovery and access receipts.")
    if not passages:
        raise Stop("insufficient_evidence", "The opened documents contain no corroborated passage for the assignment.")
    pack = {"schema_version": "EvidencePack/1", "request_sha256": digest(request),
            "assignment_sha256": digest(assignment), "sources": sources, "passages": passages,
            "material": request["material"]}
    validate(EVIDENCE, pack)
    save(out / f"evidence-{revision:02d}.json", pack)
    decide(out, "research", revision, "accepted", artifact_sha256=digest(pack), live=events)
    return pack


def remove_invented_exclusions(request, assignment):
    """Do not let a derived research question silently forbid requested material."""
    caller = " ".join([request["question"], request["objective"], *request["scope"]]).casefold()
    result = []
    for requirement in assignment["requirements"]:
        question = requirement["question"]
        restriction = re.fullmatch(
            r"(.+?)\s+without\s+(mentioning|discussing|including|explaining)\s+([^,;?!]+)([?!]?)",
            question, re.IGNORECASE,
        )
        if not restriction:
            result.append(requirement)
            continue
        body, verb, topic, punctuation = restriction.groups()
        target = topic.strip().rstrip(".").casefold()
        base = {"mentioning": "mention", "discussing": "discuss", "including": "include",
                "explaining": "explain"}[verb.casefold()]
        explicit = re.search(rf"(?:without {verb.casefold()}|do not {base}|don't {base}|exclude|omit) "
                             rf"{re.escape(target)}\b", caller)
        if target and not explicit:
            question = body.rstrip(" ,;") + punctuation
        result.append({**requirement, "question": question})
    return {**assignment, "requirements": result}


def prepare(args):
    if getattr(args, "web", False):
        repair_limit()
        from .reviewer_v8 import REVIEW_PROFILES
        from .semantic import require_legacy_bundle

        profile = os.getenv("BRIEFGEN_REVIEW_PROFILE")
        if profile and profile not in REVIEW_PROFILES:
            raise ValueError(f"unknown reviewer profile: {profile}")
        if getattr(args, "prior_run", None):
            require_legacy_bundle(read(args.prior_run / "bundle.json"))
        root = args.tandem_root.resolve()
        call = Calls.for_tandem(args.out, root, args.lease)
        with call.tandem(root):
            return prepare_with_model(args, call)
    return prepare_with_model(args, Calls(args.out, args.runtime, args.weights, args.lease))


def prepare_with_model(args, call):
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    raw = args.input.read_text()
    incoming = request_input(args.input, args.text)
    if getattr(args, "rejection", None):
        from .semantic import respond_to_intake

        return respond_to_intake(args, call, incoming)
    if getattr(args, "draft_from", None):
        from .semantic import resume_draft

        return resume_draft(args, call, incoming)
    if getattr(args, "research_from", None):
        from .semantic import resume_research

        return resume_research(args, call, incoming)
    (out / "original-request.txt").write_text(raw)
    if args.text:
        normalized = call("normalize-request", SKILLS / "evaluate/v2/normalize.md", incoming,
                          obj(clarification={"type": ["string", "null"]}, request=REQUEST), 1300)
        if normalized["clarification"]:
            decide(out, "evaluate", 1, "needs_input", reason=normalized["clarification"])
            raise Stop("caller_input_required" if getattr(args, "web", False) else "needs_input",
                       normalized["clarification"])
        request = normalized["request"]
    else:
        request = validate(REQUEST, incoming)
    index(request["material"])
    if request["delivery"]["min_seconds"] > request["delivery"]["max_seconds"]:
        raise ValueError("minimum duration exceeds maximum duration")
    request_path = out / "topic-request.json"
    if request_path.exists() and read(request_path) != request:
        raise ValueError("request changed; use a new run directory")
    save(request_path, request)
    web = getattr(args, "web", False)
    if not web and (clarification := missing_decision(request)):
        decide(out, "evaluate", 1, "needs_input", reason=clarification, policy="assignment-preflight/v1")
        raise Stop("needs_input", clarification)
    schema = ASSIGNMENT if not web else obj(
        clarification={"type": ["string", "null"]},
        requirements=seq(obj(question=TEXT), 0, 7), searches=seq(TEXT, 0, 5))
    assignment = call("evaluate-01", SKILLS / "evaluate" / ("web.md" if web else "v2/SKILL.md"),
                      request, schema, 850)
    if assignment["clarification"]:
        decide(out, "evaluate", 1, "needs_input", reason=assignment["clarification"])
        raise Stop("caller_input_required" if web else "needs_input", assignment["clarification"])
    if web:
        from .protocol import assignment_with_ids

        assignment = assignment_with_ids(assignment)
    elif os.getenv("BRIEFGEN_PROTECT_ASSIGNMENT_SCOPE") == "1":
        adjusted = remove_invented_exclusions(request, assignment)
        if adjusted != assignment:
            save(out / "assignment-scope-decision.json", {"before": assignment, "after": adjusted})
            assignment = adjusted
    index(assignment["requirements"])
    save(out / "research-assignment.json", assignment)
    decide(out, "evaluate", 1, "accepted", artifact_sha256=digest(assignment))
    if not web and any((out / "retrieval").glob("r*-*.json")):
        confirm_live(out)
    feedback = read(args.feedback) if args.feedback else []
    if web:
        from .semantic import run

        return run(out, call, request, assignment, feedback)
    return synthesize(out, call, request, assignment,
                      lambda revision, findings: research(out, call, request, assignment, revision, findings),
                      feedback)


def synthesize(out, call, request, assignment, evidence_for_revision, feedback=(), *, web=False):
    """Use the provided evidence route; production always passes live research."""
    skill_version = "v6" if web else os.getenv("BRIEFGEN_SYNTHESIS_SKILL", "v1")
    if skill_version not in {f"v{number}" for number in range(1, 21)}:
        raise ValueError("unknown synthesis skill version")
    numbered = skill_version not in {"v1", "v2", "v3", "v4", "v5"}
    role_check = skill_version in {"v17", "v18", "v19", "v20"}
    latest = skill_version in {"v16", "v17", "v18", "v19", "v20"}
    compiled = skill_version in {"v18", "v19", "v20"}
    rate_examples = skill_version in {"v19", "v20"}
    base_skill = "v17" if role_check and skill_version != "v20" else "v6" if numbered else skill_version
    synthesis = SKILLS / "synthesize" / base_skill
    reviewer_version = "v4" if web else os.getenv(
        "BRIEFGEN_REVIEW_SKILL", "v2" if skill_version not in {"v1", "v2"} else skill_version)
    if reviewer_version not in {"v1", "v2", "v3", "v4"}:
        raise ValueError("unknown brief reviewer version")
    reviewer = SKILLS / "synthesize/web-review.md" if web else SKILLS / "synthesize" / reviewer_version / "review.md"
    prior = None
    for revision in ((1, 2) if web else (1, 2, 3)):
        if revision > 1 and (ledger := os.getenv("BRIEFGEN_REPAIR_LEDGER")):
            from .repair_budget import claim

            if claim(Path(ledger), str(out.resolve()), "brief", revision) is None:
                raise Stop("repair_budget_exhausted", "The job has used all three content repairs.")
        if revision == 1 or any(f["kind"] == "missing_evidence" for f in feedback):
            try:
                pack = evidence_for_revision(revision, feedback)
            except Stop as error:
                decide(out, "research", revision, error.status, reason=str(error))
                raise
        packet = {"request": request, "requirements": assignment["requirements"],
                  "passages": [{k: v for k, v in p.items() if k not in {"start", "end", "context"}}
                               for p in pack["passages"][:10]],
                  "sources": [{"id": s["id"], "publisher": s["publisher"]} for s in pack["sources"]],
                  "findings_to_resolve": feedback}
        schema = (numbered_content_schema(packet) if numbered
                  else bound_content_schema(packet) if skill_version == "v5" else BODY)
        author_packet = dict(packet)
        if prior is not None:
            # Keep the actual affected explanation and IDs available for a
            # targeted repair, without sending a second copy of the source pack.
            author_packet["previous_explanation"] = {key: prior[key] for key in
                                                     ("introduction", "steps", "conclusion", "terms", "transfer")}
        try:
            prepared = []
            skill = SKILLS / "synthesize/web.md" if web else synthesis / "SKILL.md"
            if compiled:
                from .quantity_roles import round_trip_derivations

                prepared, examples = round_trip_derivations(packet)
                if not prepared and rate_examples:
                    from .speed_cases import speed_derivations

                    prepared, examples = speed_derivations(packet)
                if prepared:
                    save(out / f"computed-examples-{revision:02d}.json", examples)
                    author_packet["computed_examples"] = examples
                    schema["properties"]["derivations"] = {
                        "type": "array", "items": {"type": "string"}, "maxItems": 0}
                    if rate_examples:
                        givens = list(dict.fromkeys(row["givens"] for row in examples))
                        schema["properties"]["example"]["properties"]["origin"] = seq(choices(*givens), 1)
                    skill = SKILLS / ("synthesize/v19/SKILL.md" if rate_examples else "synthesize/v18/SKILL.md")
            content = call(f"synthesize-{revision:02d}", skill, author_packet, schema, 3100)
            if numbered:
                content = numbered_content(content)
            if prepared:
                content["derivations"] = prepared
            save(out / f"draft-content-{revision:02d}.json", content)
            if numbered and skill_version != "v6":
                content = repair_measurement_refs(content, packet, call, revision, pairwise=skill_version != "v7",
                                                  scoped=role_check)
            if latest and prior is not None:
                content = retain_referenced_caller_facts(content, prior, request, assignment["requirements"])
            if skill_version not in {f"v{n}" for n in range(1, 9)}:
                content = repair_transfer_question(content, packet, call, revision, focused=skill_version != "v9",
                                                   bind_case=skill_version not in {"v9", "v10"},
                                                    isolate=latest or skill_version in {"v12", "v13", "v14", "v15"},
                                                    require_case_fact=latest or skill_version in {"v13", "v14", "v15"},
                                                    retain_caller_case=latest or skill_version in {"v14", "v15"},
                                                    repair_dir=out)
            if latest or skill_version == "v15":
                content = repair_explanation_refs(content, packet, call, revision)
        except Stop:
            raise
        except ValueError as error:
            feedback = [{"kind": "fidelity", "location": "content output", "observation": str(error),
                         "correction": "Return the complete explanation matching the exact schema.", "evidence_ids": []}]
            decide(out, "synthesize", revision, "repair", findings=feedback)
            continue
        prior = content
        brief = {"schema_version": "ContentBrief/1", "request_sha256": digest(request),
                 "evidence_sha256": digest(pack), "revision": revision, "content": content}
        save(out / f"content-brief-{revision:02d}.json", brief)
        feedback = []
        try:
            check_brief(request, pack, brief, role_check=role_check)
        except ValueError as error:
            feedback.append({"kind": "fidelity", "location": "content", "observation": str(error),
                             "correction": "Correct the reference, prerequisite or exact derivation.", "evidence_ids": []})
        review_packet = {**packet, "findings_to_resolve": [], "candidate": content}
        try:
            schema = CONCISE_CRITIQUE if reviewer_version in {"v3", "v4"} else CRITIQUE
            if web:
                schema = obj(decision=choices("accept", "revise"), findings=schema["properties"]["findings"])
            review = call(f"review-brief-{revision:02d}", reviewer, review_packet, schema, 1500)
            if web and (review["decision"] == "accept") != (not review["findings"]):
                raise ValueError("brief review decision contradicts its findings")
            feedback.extend(review["findings"])
        except ValueError as error:
            decide(out, "synthesize", revision, "withheld", artifact_sha256=digest(brief), reason=str(error))
            raise Stop("withheld", str(error)) from error
        decide(out, "synthesize", revision, "repair" if feedback else "accepted",
               artifact_sha256=digest(brief), findings=feedback)
        if not feedback:
            readable_brief(out, request, pack, content)
            save(out / "exact-calculations.json", [{**check, "fact_id": row["id"]} for row in content["facts"]
                                                  for check in stated_percentages(row["proposition"])])
            return {"schema_version": "BriefBundle/1", "request": request, "evidence": pack,
                    "brief": brief, "assignment": assignment}
    raise Stop("withheld", "; ".join(f"{f['location']}: {f['observation']}" for f in feedback))
