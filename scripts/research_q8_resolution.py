"""Research-only combination of scoped findings and one-target proposals. No grading key is used."""
from copy import deepcopy
import json

from briefgen.contracts import canonical
from briefgen.evidence_refs import resolve_quote
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_passage_objections import apply_decisions, candidates_for, classify, objection_messages
from scripts.research_q8_direct import ARM as DIRECT
from scripts.research_q8_final_contracts import locator_only
from scripts.research_q8_gate_diagnostics import MERGE
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_json_gate import adjudication_messages, decision_schema, parse_adjudication
from scripts.research_q8_json_repair import REPAIR_FORMAT, REPAIR_SCHEMA, parse_replacement
from scripts.research_q8_plain import claims
from scripts.research_task_architecture import SCOPES, joined


def adjudicate(user, row, arm, submit):
    """Reproduce the historical factual-overlap check with the original complete user message."""
    # Historical candidate order and field order came from reading a canonical JSON receipt.
    checked = json.loads(canonical(row))
    items = candidates_for(checked, recorded_overlap=True)
    # An objection can duplicate a binding gap. BIND_ONLY cannot settle an open question.
    if (not items or checked["unmatched_binding_observations"] or checked["unmatched_application_observations"]
            or any(f["kind"] == "withhold" for t in checked["tasks"].values() for f in t["findings"])):
        return checked, {}
    messages = objection_messages(user, items, typed_actions=True)
    schema = None
    if arm == "B":
        messages = adjudication_messages(messages, items)
        schema = decision_schema(items)
    status, text = submit("objection", messages, schema)
    verdict = {"verified": False, "findings": [], "status": status["status"]}
    if status["scorable"]:
        try:
            selected = (parse_adjudication(text, items) if schema else classify(text, items, typed_actions=True))
        except ValueError as error:
            verdict["protocol_error"] = str(error)
        else:
            verdict.update(verified=True, dispositions=selected)
            apply_decisions(checked, items, selected, verdict)
    checked["tasks"]["objection_check"] = verdict
    return joined(checked["tasks"]), items


def validated_targets(packet, row):
    """Recheck locations, authorizations and exact witnesses before passing a target to a writer."""
    if row["disposition"] not in {"material_correction", "citation_repair"}:
        return {}
    source_text = {s["id"]: s["quote"] for s in packet["retained_excerpts"]}
    original = claims(packet)
    groups = {}
    for role, task in row["tasks"].items():
        if not task["verified"]:
            raise ValueError("unverified role in proposed edits")
        for finding in task["findings"]:
            kind, loc, src = finding["kind"], finding["location"], finding["source"]
            authorized = set().union(*packet["citation_map"][loc].values())
            group = groups.setdefault(loc, {"original": original[loc], "kind": kind, "findings": [],
                                            "binding_additions": [], "replacement_options": []})
            if group["kind"] != kind or not finding["reason"].strip():
                raise ValueError("incompatible findings at one location")
            proposal = {"role": role, **finding}
            if kind == "citation_repair" or role == "recorded_facts":
                start, end = finding["witness_offsets"]
                evidence = source_text[src]
                witness = evidence[start:end]
                if (not 0 <= start < end <= len(evidence) or resolve_quote(evidence, witness) != (start, end)
                        or finding.get("source_quote", witness) != witness):
                    raise ValueError("source witness cannot be verified uniquely")
                proposal["source_quote"] = witness
            if kind == "citation_repair":
                if role != "bindings" or src in authorized or src in group["binding_additions"]:
                    raise ValueError("invalid binding addition")
                group["binding_additions"].append(src)
            elif kind == "material_correction":
                worked = loc.startswith(("example/", "transfer/"))
                if (role not in {"applications", "recorded_facts", "explanations"}
                        or (role == "applications" and not worked) or (role == "explanations" and worked)
                        or (src != "-" and src not in authorized)):
                    raise ValueError("material edit crosses target or evidence boundary")
                options = group["replacement_options"]
                drafts = [finding["replacement"]] if "replacement" in finding else finding["replacement_options"]
                for text in drafts:
                    if not text.strip() or locator_only(text, loc, loc.partition("[")[0]):
                        raise ValueError("missing draft or locator in place of teaching text")
                    match = next((option for option in options if option["text"] == text), None)
                    if match is None:
                        options.append({"text": text, "roles": [role]})
                    elif role not in match["roles"]:
                        match["roles"].append(role)
            else:
                raise ValueError("unrecognized edit")
            group["findings"].append(proposal)
    if not groups:
        raise ValueError("actionable disposition without a verified target")
    return groups


def repair_messages(user, loc, group):
    if group["kind"] != "material_correction":
        raise ValueError("the writer can only receive a material target")
    instruction = (MERGE.partition("Return CASE|")[0] + REPAIR_FORMAT +
                   " Write the actual sentence(s) the learner should read at this location, with no "
                   "directions to an editor. A condition on what the evidence can establish is not a "
                   "condition on the actual state of the world. Do not turn a sufficient condition "
                   "into a necessary one.")
    content = (f"Edit target {loc}\nOriginal: {group['original']}\n"
               "Findings and proposals for this target only:\n" +
               json.dumps(group["findings"], ensure_ascii=False))
    return [{"role": "system", "content": instruction}, user, {"role": "user", "content": content}]


def resolve(user, tasks, arm, submit, *, write_single, screen=False):
    """Compute a candidate. A direct sole draft and a writer's answer both require independent grading."""
    packet = check_packet(user)
    worked = any(packet["complete_brief"][k] is not None for k in ("example", "transfer"))
    expected = {role for role in SCOPES if worked or role != "applications"}
    if screen:
        if arm != DIRECT or not worked:
            raise ValueError("unexpected application screen")
        expected = {"applications"}
    if set(tasks) != expected or arm not in {"A", "B", "C", DIRECT}:
        raise ValueError("missing or extra role or unknown review arm")
    primary = joined(tasks)
    checked, objections = (primary, {}) if arm == DIRECT else adjudicate(user, primary, arm, submit)
    result = {"initial": primary, "objections": objections, "checked": checked, "edits": {}, "targets": {},
              "disposition": checked["disposition"]}
    try:
        groups = validated_targets(packet, checked)
    except (KeyError, ValueError) as error:
        return {**result, "disposition": "incomplete", "validation_error": str(error)}
    result["targets"] = groups
    withheld, incomplete = False, False
    for number, (loc, group) in enumerate(groups.items(), 1):
        edit = {"binding_additions": group["binding_additions"]}
        result["edits"][loc] = edit
        if group["kind"] == "citation_repair":
            edit["method"] = "attachment"
            continue
        options = group["replacement_options"]
        if len(options) == 1 and not write_single:
            edit.update(method="sole", replacement=options[0]["text"])
            continue
        messages = repair_messages(user, loc, group)
        label = f"repair-{number:02}"
        status, text = submit(label, messages, REPAIR_SCHEMA)
        verification = parse_replacement(text, status, "assigned", loc)
        edit.update(method="writer", label=label, verified=verification["verified"])
        if not verification["verified"]:
            edit["error"] = verification.get("protocol_error", verification["status"])
            incomplete = True
        else:
            edit.update(verification["proposals"]["assigned"])
            withheld |= "withhold" in edit
    if incomplete or withheld:
        result["disposition"] = "incomplete" if incomplete else "withhold"
    return result


def citation_copy(user, result):
    """Apply explicit fact attachments in memory and rederive the maps for an isolated rereview."""
    if result["disposition"] != "citation_repair" or not result["edits"]:
        raise ValueError("need an isolated citation-only decision")
    original = check_packet(user)
    if original["material_roles"]:
        raise ValueError("this research copy only handles these frozen no-material packets")
    packet = deepcopy(original)
    brief = packet["complete_brief"]
    facts = {"facts/" + row["id"]: row for row in brief["facts"]}
    sources = {s["id"] for s in packet["retained_excerpts"]}
    required, added = set(), set()
    for loc, edit in result["edits"].items():
        if (set(edit) != {"binding_additions", "method"} or edit["method"] != "attachment"
                or not edit["binding_additions"]):
            raise ValueError("a citation-only edit cannot change prose")
        if loc not in original["citation_map"]:
            raise ValueError("unknown citation target")
        previous = set().union(*original["citation_map"][loc].values())
        for ref in edit["binding_additions"]:
            if ref not in sources or ref in previous or (loc, ref) in required:
                raise ValueError("unavailable or duplicate attachment")
            required.add((loc, ref))
            if loc in facts:
                facts[loc]["evidence_ids"].append(ref)
                added.add((loc, ref))
    if not added:
        raise ValueError("no explicit fact attachment for an isolated copy")
    regenerated = whole_packet({"request": packet["original_request"], "assignment": packet["assignment"],
                                "brief": {"content": brief},
                                "evidence": {"passages": packet["retained_excerpts"], "material": []}})
    if claims(regenerated) != claims(original) or regenerated["checked_calculations"] != original["checked_calculations"]:
        raise ValueError("teaching or arithmetic changed")
    for loc, binding in packet["citation_map"].items():
        updated = regenerated["citation_map"][loc]
        if not set().union(*binding.values()) <= set().union(*updated.values()):
            raise ValueError("lost an existing binding")
        binding.update(updated)
    for loc, ref in required:
        if ref not in set().union(*packet["citation_map"][loc].values()):
            raise ValueError("fact attachment did not cover every independently asserted location")
    if packet != regenerated:
        raise ValueError("isolated copy differs from the reconstructed packet")
    return messages_for(packet)[1]
