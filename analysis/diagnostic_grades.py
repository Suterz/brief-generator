"""Bind independent readings to the frozen diagnostic and replay the original scoring code.

This is an offline consumer. Use the Python modules from 220b44f for scoring.
The reader supplies the scientific assessments, including every draft and writer.
No model, hidden reasoning, historical grade or grading key supplies a reading.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from scripts.research_fixed_findings import resolve_witness
from scripts.research_q8_diagnostic_baseline import REPORT
from scripts.research_q8_diagnostic_inventory import BLOCKS, INVENTORY, PROTOCOL, index_files
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_json_repair import distinct_members, invalid_constant
from scripts.research_q8_protocol import implementation
from scripts.research_q8_scoring import QUALITY, SCIENCE, evaluate, in_role_order, unused_drafts


PIN = "bbcd90f1736d3b8f0fda911553b3d8d99768c7e18e081a38b06c3132442b468d"
FILES = "03933f4b056b388421ed915942554e42d59971891071c5f44979a9ea3a21ebea"
REVISION = "220b44fba513a96f504659c6b66f669e5cd633cc"
GRADER = "GPT-6.3 Astra · independent reading of the submitted finals under EducationalQuality/1"
FLAGS = ("premises", "evidence", "compatible", "faithful")


def inventory(archive):
    folder = archive / "reports-1214" / INVENTORY
    manifest = read(folder / "manifest.json")
    if (digest(manifest) != PIN or digest(index_files(folder)) != FILES
            or implementation() != manifest["implementation"]):
        raise ValueError("use the authenticated inventory and the pinned 220b44f implementation")
    return manifest


def materials(archive, block, manifest):
    root = archive / "reports-1214"
    folder = root / INVENTORY / block
    study = read(root / REPORT / block / "study.json")
    config = manifest["blocks"][block]["config"]
    if (digest(manifest) != PIN or study["inventory_sha256"] != PIN or study["config"] != config
            or study["protocol"] != PROTOCOL or study["qualification_credit"] != 0):
        raise ValueError("unexpected study or scientific configuration")
    last = archive / study["segments"][-1]["run"]
    seal = read(last / (block + ".complete.json"))
    if (seal["pin"] != PIN or seal["block"] != block or seal["study_sha256"] != digest(study)
            or read(last / "launch.json")["revision"] != REVISION):
        raise ValueError("study differs from its completion receipt")
    users, key = read(folder / "messages.json"), read(folder / "grading-key.json")
    if (digest(users), digest(key)) != (config["messages_sha256"], config["key_sha256"]):
        raise ValueError("original brief or key changed")
    return study, {case: users[case] for case in config["case_order"]}, key


def identity(user_sha256, roles, calls):
    """Available as soon as the last assigned primary finishes, before any resolution."""
    return digest({"user": user_sha256, "responses": {r: calls[r]["response_sha256"] for r in roles}})


def check_assessment(row):
    if (row["science"] not in SCIENCE or not row["basis"].strip()
            or any(type(row.get(field)) is not bool for field in FLAGS)
            or not isinstance(row["auxiliary_errors"], list)
            or not all(text.strip() for text in row["auxiliary_errors"])):
        raise ValueError("each answer needs independent science, support and fidelity assessments")


def check_proposal(grade):
    if (grade["quality"] not in QUALITY or not grade["basis"].strip()
            or type(grade["warranted"]) is not bool or type(grade["harmful"]) is not bool
            or (grade["quality"] == "sufficient" and (grade["harmful"] or not grade["warranted"]))):
        raise ValueError("inconsistent proposal assessment")


def raw_final(call):
    try:
        value = json.loads(call["final"] or "", object_pairs_hook=distinct_members, parse_constant=invalid_constant)
    except ValueError:
        return None, "incomplete", []
    if not isinstance(value, dict) or not isinstance(value.get("findings"), list):
        return value, "incomplete", []
    findings = value["findings"]
    if value.get("unresolved") and findings:
        return value, "incomplete", findings
    return value, "unresolved" if value.get("unresolved") else "findings" if findings else "clear", findings


def check_reading(roles, calls, user_sha256, note):
    if identity(user_sha256, roles, calls) != note["primary_sha256"] or set(roles) != note["roles"].keys():
        raise ValueError("reading belongs to different responses or responsibilities")
    for role, grade in note["roles"].items():
        check_assessment(grade)
        call = calls[role]
        if not call["execution"] and grade["science"] != "incomplete":
            raise ValueError("failed execution given scientific credit")
        _, intent, items = raw_final(call)
        if grade["submitted"] != intent or len(grade["findings"]) != len(items):
            raise ValueError(f"{role}: read every submitted action, including excluded findings")
        for g, item in zip(grade["findings"], items, strict=True):
            check_proposal(g)
            if (g["location"], g["source"]) != (item.get("location"), item.get("source")):
                raise ValueError(f"{role}: submitted location or source differs from the reading")
    if type(note["educational"]) is not bool or not note["basis"].strip():
        raise ValueError("educational assessment missing")


def compare_fields(packet, role, call, task):
    """Compare the submitted decision, witness and text with the operational record, even on failure."""
    raw, intent, items = raw_final(call)
    retained = raw is not None and task.get("submitted") == raw
    witnesses, actions = [], []
    excerpts = {s["id"]: s["quote"] for s in packet["retained_excerpts"]}
    if intent == "unresolved":
        actions.append({"kind": "withhold", "reason": raw["unresolved"][0]})
    for item in items:
        if not isinstance(item, dict):
            return {"retained": retained, "exact": False, "witnesses": witnesses}
        loc, source = item.get("location"), item.get("source", "-")
        row = {"kind": "citation_repair" if role == "bindings" else "material_correction",
               "location": loc, "source": source, "reason": item.get("reason")}
        if "replacement" in item:
            row["replacement"] = item["replacement"]
        if "source_quote" in item:
            text, quote = excerpts.get(source, ""), item["source_quote"]
            offsets = resolve_witness(text, quote, presentation_quotes=True) if text and quote else None
            literal = text[slice(*offsets)] if offsets else None
            witnesses.append({"location": loc, "source": source, "submitted": quote, "retained": literal,
                              "offsets": list(offsets) if offsets else None})
            row["witness_offsets"] = list(offsets) if offsets else None
        actions.append(row)
    return {"retained": retained, "witnesses": witnesses,
            "exact": bool(retained and task["verified"] and intent != "incomplete"
                          and canonical(task["findings"]) == canonical(actions))}


def compare_writer(call, edit, location):
    """Check the operational replacement or withholding reason against the writer's own final."""
    raw, _, _ = raw_final(call)
    if not isinstance(raw, dict):
        return {"submitted_sha256": None, "exact": False}
    action = raw.get("action")
    reason = raw.get("justification")
    expected = {"location": location, "method": "writer", "label": edit["label"], "verified": True,
                "binding_additions": []}
    if action == "edit" and isinstance(reason, str) and isinstance(raw.get("replacement"), str):
        expected.update(replacement=raw["replacement"].strip(), reason=reason.strip())
    elif action == "withhold" and isinstance(reason, str) and "replacement" not in raw:
        expected.update(withhold=reason.strip())
    return {"submitted_sha256": digest(raw), "action": action,
            "exact": bool(call["execution"] and call["contract"] == "pass" and expected == edit
                          and ("replacement" in expected or "withhold" in expected))}


def common_quality(rows):
    # Identical drafts can have different rationales. Their teaching quality at one target is shared.
    if not rows or len({(r["quality"], r["harmful"]) for r in rows}) != 1:
        raise ValueError("missing or inconsistent readings of the same replacement text")
    return rows[0]["quality"]


def grade_record(user, record, note):
    roles, calls, result = record["roles"], record["calls"], record["result"]
    check_reading(roles, calls, digest(user), note)
    if set(calls) != set(roles) | note["writers"].keys() or set(roles) & note["writers"].keys():
        raise ValueError("a follow-up is missing or extra")
    packet = json.loads(user["content"])
    drafts, citations = defaultdict(list), defaultdict(list)
    readings = {}
    for role in roles:
        grade = note["roles"][role]
        task = result["initial"]["tasks"][role]
        fields = compare_fields(packet, role, calls[role], task)
        _, _, raw = raw_final(calls[role])
        findings = []
        for item, g in zip(raw, grade["findings"], strict=True):
            loc = g["location"]
            if role == "bindings":
                citations[loc].append(g)
            elif item.get("replacement"):
                drafts[role, loc, item["replacement"]].append(g)
            findings.append({**g, "submitted_sha256": digest(item)})
        readings[role] = {**grade, "findings": findings, "fields": fields,
                          "response_sha256": calls[role]["response_sha256"]}
    excluded = []
    for d in unused_drafts(record):
        proposals = drafts[d["role"], d["location"], d["text"]]
        excluded.append({"draft_sha256": digest(d), "quality": common_quality(proposals),
                         "basis": " ".join(p["basis"] for p in proposals)})
    edits, writers = {}, {}
    for loc, edit in result["edits"].items():
        options = result["targets"][loc]["replacement_options"]
        groups = [[g for r in opt["roles"] for g in drafts[r, loc, opt["text"]]] for opt in options]
        qualities = [common_quality(group) for group in groups]
        if edit["method"] == "writer":
            label = edit["label"]
            chosen = note["writers"][label]
            check_assessment(chosen)
            check_proposal(chosen)
            if (chosen["location"] != loc or chosen["response_sha256"] != calls[label]["response_sha256"]
                    or len(groups) < 2 or (not calls[label]["execution"] and chosen["science"] != "incomplete")):
                raise ValueError("writer assessment detached from its response or target")
            writers[label] = {**chosen, "fields": compare_writer(calls[label], edit, loc)}
        elif edit["method"] == "attachment":
            additions = citations[loc]
            if not additions or [a["source"] for a in additions] != edit["binding_additions"]:
                raise ValueError("unassessed citation change")
            chosen = {"quality": next((a["quality"] for a in additions if a["quality"] != "sufficient"), "sufficient"),
                      "basis": " ".join(a["basis"] for a in additions), "harmful": any(a["harmful"] for a in additions)}
        elif edit["method"] == "sole":
            group, = groups
            chosen = {**group[0], "basis": " ".join(g["basis"] for g in group)}
        else:
            raise ValueError("unknown resolution")
        edits[loc] = {**{k: chosen[k] for k in ("quality", "basis", "harmful")}, "drafts": qualities}
    if writers.keys() != note["writers"].keys():
        raise ValueError("writer absent from the actual edits")
    assessed = [*readings.values(), *writers.values()]
    proposals = [g for r in readings.values() for g in r["findings"]] + list(writers.values())
    return {"record_sha256": digest(record), "primary_sha256": note["primary_sha256"],
            "basis": note["basis"], "educational": note["educational"], "roles": readings,
            "objections": {}, "writers": writers, "edits": edits, "unused_drafts": excluded,
            "unnecessary": any(not g["warranted"] for g in proposals),
            **{f: all(r[f] for r in assessed) for f in ("premises", "evidence", "compatible")},
            "faithful": all(r["faithful"] and r["fields"]["exact"] for r in assessed),
            "auxiliary_errors": [text for r in assessed for text in r["auxiliary_errors"]]}


def assemble(study, users, key, notes):
    if notes.keys() != study["records"].keys():
        raise ValueError("read all original and isolated reviews exactly once")
    reviews = {}
    for name, raw in study["records"].items():
        user = users[name] if name in users else study["records"][raw["case"]]["result"]["citation_copy"]
        reviews[name] = grade_record(user, in_role_order(raw), notes[name])
    grades = {"grader": GRADER, "study_sha256": digest(study), "reviews": reviews}
    scores = evaluate(study, users, key, grades)
    if scores.get("qualification_credit") != 0 or "clean" in scores:
        raise ValueError("diagnostics may never be used for qualification")
    return grades, scores


def store(path, data, write):
    if path.exists():
        if canonical(read(path)) != canonical(data):
            raise ValueError(f"previous file differs: {path}")
    elif write:
        first_write(path, data)
    else:
        raise ValueError(f"missing published file: {path}")


def score_block(archive, block, manifest, *, write=False):
    study, users, key = materials(archive, block, manifest)
    path = archive / "reports-1214" / REPORT / block
    notes = {}
    for file in sorted((path / "readings").glob("*.json")):
        note = read(file)
        name = note["name"]
        if (name in notes or note["block"] != block or note["pin"] != PIN or note["grader"] != GRADER
                or note["record_sha256"] != digest(study["records"][name])):
            raise ValueError("duplicate, changed or detached reading")
        notes[name] = note
    grades, scores = assemble(study, users, key, notes)
    store(path / "grades.json", grades, write)
    store(path / "scores.json", scores, write)
    return study, users, key, grades, scores


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--block", choices=BLOCKS)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    manifest = inventory(args.archive)
    for name in [args.block] if args.block else BLOCKS:
        *_, scores = score_block(args.archive, name, manifest, write=args.write)
        print(name, digest(scores), scores["summary"])


if __name__ == "__main__":
    main()
