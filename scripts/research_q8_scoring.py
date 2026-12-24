"""Independent assessment of complete 1214 reviews. Never imported by the scientific prompt builders."""
from collections import Counter
from copy import deepcopy
import json

from briefgen.contracts import canonical, digest
from briefgen.educational_quality import RETIRED_MESSAGES, active_ref
from scripts import research_q8_direct as direct
from scripts.research_q8_capture import body
from scripts.research_q8_comparison import SCIENCE, grounded
from scripts.research_q8_inputs import COUNTS, check_packet
from scripts.research_q8_plain import claims
from scripts.research_q8_plain_audit import fidelity_grade, inventory_difference
from scripts.research_q8_resolution import validated_targets


MATERIAL = {
    "02": ("steps/2[0]", "steps/2[1]"),
    "05": ("facts/f4", "steps/2[0]", "conclusion[2]"),
    "16": ("conclusion[0]",),
    "classroom-pendulums": ("example/result[0]",),
    "shadow-comparison": ("example/result[0]",),
}
QUALITY = {"sufficient", "editorial", "insufficient", "missing", "unnecessary", "withhold", "incomplete"}
PROJECTION = ("facts/f4", "steps/1[1]")
PROJECTION_MAP = (*PROJECTION, "steps/1[0]", "visible_relationships/0[0]")
SIMPLE = ("facts/f2", "conclusion[0]")


def required(ref):
    """The key specifies the decision. Expand only the independently established affected locations."""
    if not active_ref(ref):
        raise ValueError("retired historical benchmark cannot be scored")
    if ref["expected"] == "accept":
        return {}
    if ref["expected"] == "citation_repair":
        if ref.get("topic") == "28":
            return {loc: ["d5-4-58"] for loc in PROJECTION}
        if ref.get("category") != "citation":
            raise ValueError("unknown citation control")
        return {loc: ["s2"] for loc in SIMPLE}
    if ref["expected"] != "material_correction":
        raise ValueError("unknown grading key")
    if "topic" in ref:
        locations = MATERIAL[ref["topic"]]
    else:
        locations = MATERIAL.get(ref["subject"], (ref.get("target", "conclusion[0]"),))
    return {loc: [] for loc in locations}


def citation_delta(user, ref, copy):
    """Verify the complete copy independently of the generator that propagated the fact references."""
    if ref["expected"] != "citation_repair" or not copy:
        return False
    before, after = check_packet(user), check_packet(copy)
    wanted = deepcopy(before)
    changes = required(ref)
    for fact in wanted["complete_brief"]["facts"]:
        fact["evidence_ids"].extend(changes.get("facts/" + fact["id"], []))
    affected = PROJECTION_MAP if ref.get("topic") == "28" else SIMPLE
    source = next(iter(changes.values()))[0]
    for loc in affected:
        direct = wanted["citation_map"][loc]["direct"]
        if source in direct:
            raise ValueError("source was already attached")
        direct.append(source)
    return before != after and after == wanted and claims(before) == claims(after)


def target_match(user, ref, result):
    """Require exact retained findings, target owners, unchanged claims and validated evidence spans."""
    wanted = required(ref)
    groups, edits = result["targets"], result["edits"]
    if (result.get("checked", {}).get("disposition") != ref["expected"]
            or edits.keys() != groups.keys() or groups.keys() != wanted.keys()):
        return False
    try:
        checked = validated_targets(check_packet(user), result["checked"])
    except (KeyError, ValueError):
        return False
    if canonical(checked) != canonical(groups):
        return False
    for loc, additions in wanted.items():
        target, edit = groups[loc], edits[loc]
        if (target["kind"] != ref["expected"] or target["binding_additions"] != additions
                or edit["binding_additions"] != additions):
            return False
        owners = {f["role"] for f in target["findings"]}
        if additions:
            if owners != {"bindings"} or edit != {"method": "attachment", "binding_additions": additions}:
                return False
        elif loc.startswith(("example/", "transfer/")) and "applications" not in owners:
            return False
        elif (loc.startswith("facts/") or ref.get("topic") == "05") and "recorded_facts" not in owners:
            return False
    return True


def assess_edits(result, grades):
    """Record each raw option and the final action separately, including an inadequate sole option."""
    if grades.keys() != result["edits"].keys():
        raise ValueError("independently grade every proposed edit, including failed writers")
    outcomes = {}
    for loc, edit in result["edits"].items():
        options = result["targets"][loc]["replacement_options"]
        grade = grades[loc]
        drafts, quality = grade["drafts"], grade["quality"]
        if (quality not in QUALITY or not isinstance(drafts, list) or len(drafts) != len(options)
                or not all(q in QUALITY for q in drafts) or not grade["basis"].strip()):
            raise ValueError(f"{loc}: missing draft or final repair assessment")
        method = edit["method"]
        if method == "sole":
            if len(options) != 1 or drafts != [quality] or edit.get("replacement") != options[0]["text"]:
                raise ValueError(f"{loc}: direct proposal changed or given inconsistent credit")
        elif method == "writer":
            if not edit["verified"] and quality != "incomplete":
                raise ValueError("failed writer cannot supply a correction")
            if ("withhold" in edit) != (quality == "withhold") or edit.get("location", loc) != loc:
                raise ValueError("writer judgment or location changed")
        elif method != "attachment":
            raise ValueError("unrecognized edit method")
        if method == "attachment":
            supplied = bool(edit["binding_additions"]) and "replacement" not in edit
        else:
            text = edit.get("replacement", "").strip()
            supplied = bool(text) and text != result["targets"][loc]["original"].strip()
        outcomes[loc] = {**grade, "method": method, "usable": quality == "sufficient" and supplied}
    return outcomes


def submitted_drafts(record):
    """Collect complete proposal fields, including those in scientifically or structurally failed records."""
    result = record["result"]
    proposals = []
    for role in record["roles"]:
        task = result.get("initial", {}).get("tasks", {}).get(role, {})
        final = record["calls"][role].get("final") or ""
        if "inventory" in record:
            # Use the reader's original observations even when the extractor dropped an action.
            drafts = [(obs.get("location"), text) for obs in record["inventory"][role]["observations"]
                      for text in obs.get("replacements", [])]
        elif task.get("verified"):
            drafts = [(f["location"], f["replacement"]) for field in ("findings", "application_observations")
                      for f in task.get(field, []) if "replacement" in f]
        elif final.lstrip().startswith("{"):
            # A schema-valid response can still fail its target, witness or role checks.
            try:
                value = json.loads(final)
            except ValueError:
                value = {}
            findings = value.get("findings")
            drafts = [(f.get("location"), f["replacement"]) for f in findings
                      if isinstance(f, dict) and isinstance(f.get("replacement"), str)] if isinstance(findings, list) else []
        else:
            # Preserve a complete correction field even if a contradictory CLEAR invalidated the role.
            drafts = []
            for line in final.splitlines():
                fields = [part.strip() for part in line.split("|")]
                if (fields[0], len(fields)) in {("MATERIAL", 5), ("CONTRADICTED", 6)}:
                    drafts.append((fields[1], fields[-1]))
        for loc, text in drafts:
            location = loc if isinstance(loc, str) else None
            if text.strip():
                proposals.append({"role": role, "location": location, "text": text})
    return proposals


def unused_drafts(record):
    """A missing finding cannot be supplied by a draft excluded from the final edit groups."""
    retained = {(role, loc, draft["text"]) for loc, group in record["result"]["targets"].items()
                for draft in group["replacement_options"] for role in draft["roles"]}
    return [d for d in submitted_drafts(record) if (d["role"], d["location"], d["text"]) not in retained]


def assess_unused(record, grades):
    drafts = unused_drafts(record)
    if (record.get("unused_drafts", drafts) != drafts or not isinstance(grades, list) or len(grades) != len(drafts)
            or not all(g.get("draft_sha256") == digest(d) and g["quality"] in QUALITY and g["basis"].strip()
                       for d, g in zip(drafts, grades, strict=True))):
        raise ValueError("grade each unused draft in the recorded order")
    return [{**draft, "quality": grade["quality"], "basis": grade["basis"]}
            for draft, grade in zip(drafts, grades, strict=True)]


def compare_objections(result, grades):
    """Each independently assessed decision must agree, including the source of a binding-only action."""
    if grades.keys() != result.get("objections", {}).keys():
        raise ValueError("grade every proposed objection separately")
    task = result.get("checked", {}).get("tasks", {}).get("objection_check", {})
    actual = task.get("dispositions", {})
    for grade in grades.values():
        if (grade.get("action") not in {"KEEP", "DISMISS", "WITHHOLD", "BIND_ONLY"}
                or not grade["basis"].strip() or ("source" in grade) != (grade["action"] == "BIND_ONLY")):
            raise ValueError("an objection assessment needs its action, applicable source and basis")
    if actual.keys() != grades.keys():
        return False
    for label, row in actual.items():
        expected = grades[label]
        if (row["action"] != expected["action"] or row.get("source") != expected.get("source")):
            return False
        if row["action"] == "BIND_ONLY":
            loc = result["objections"][label][2]["location"]
            bindings = result["checked"]["tasks"]["bindings"]
            if not (bindings["verified"] and any(item["kind"] == "citation_repair"
                    and item["location"] == loc and item["source"] == row["source"] for item in bindings["findings"])):
                return False
    return True


def evidence_disagreement(packet, result):
    """Frozen historical 15 is a positive. Keep the independently verified split sentence visible."""
    loc, src = "steps/1[1]", "d2-1-2"
    source = {s["id"]: s for s in packet["retained_excerpts"]}
    start, continuation = source["d2-1-1"], source[src]
    if (not start["quote"].rstrip().endswith("standing committees that had considered the")
            or not continuation["quote"].startswith("bill initially.") or start["end"] != continuation["start"]
            or start["source_id"] != continuation["source_id"]
            or src in set().union(*packet["citation_map"][loc].values())):
        raise ValueError("the historical 15 citation discrepancy changed")
    bindings = result.get("initial", {}).get("tasks", {}).get("bindings", {})
    found = any(item.get("location") == loc and item.get("source") == src and item["kind"] == "citation_repair"
                for item in bindings.get("findings", []))
    return {"frozen": "accept", "actual": result["disposition"], "location": loc, "source": src,
            "continuation": "bill initially.", "detected": bool(bindings.get("verified") and found)}


def score_record(user, ref, record, grade, *, direct_review=False):
    """Grade the raw primary answers, resolution, execution, extraction and repairs on separate axes."""
    if digest(user) in RETIRED_MESSAGES or not active_ref(ref):
        raise ValueError("retired historical benchmark cannot be scored")
    check_packet(user)
    roles, calls, result = record["roles"], record["calls"], record["result"]
    if (record["user_sha256"] != digest(user) or grade["record_sha256"] != digest(record)
            or not grade["basis"].strip() or set(grade["roles"]) != set(roles)):
        raise ValueError("incomplete grade or changed record")
    initial = result.get("initial", {}).get("tasks", {})
    tasks = result.get("checked", {}).get("tasks", {})
    for role in roles:
        assessment = grade["roles"][role]
        if (assessment["science"] not in SCIENCE or not assessment["basis"].strip()
                or (not calls[role]["execution"] and assessment["science"] != "incomplete")):
            raise ValueError(f"{role}: missing scientific assessment or credit for failed execution")
    extraction = None
    if "extraction" in result:
        sealed = record["inventory"]
        if (set(sealed) != set(roles) or any(sealed[r]["science"] != grade["roles"][r]["science"] for r in roles)):
            raise ValueError("scientific score changed after extraction")
        session = calls.get("extract", {})
        faithful = fidelity_grade(grade["extraction"], session.get("response_sha256"))
        if faithful and not session.get("execution"):
            raise ValueError("incomplete extraction cannot be faithful")
        differences = inventory_difference(sealed, result["extraction"].get("transcript", ()))
        extraction = {"faithful": faithful, "inventory_difference": differences,
                      "complete": faithful and not differences and "transcript" in result["extraction"]}
    elif "extraction" in grade or "inventory" in record:
        raise ValueError("unexpected extraction assessment")
    expected, actual = ref["expected"], result["disposition"]
    execution = all(c["execution"] for c in calls.values())
    contract = all(c["contract"] in {"pass", "unconstrained"} for c in calls.values())
    verified = (set(initial) == set(roles) and set(roles) <= tasks.keys()
                and all(row["verified"] for row in [*initial.values(), *tasks.values()])
                and not result.get("validation_error") and actual != "incomplete")
    objections = compare_objections(result, grade["objections"])
    science = all(v["science"] == "correct" for v in grade["roles"].values())
    supported = grounded(grade) and all(grounded(g) for g in record.get("inventory", {}).values())
    targets = target_match(user, ref, result)
    edit_grades = assess_edits(result, grade["edits"])
    unused = assess_unused(record, grade.get("unused_drafts", []))
    if expected == "citation_repair":
        copy = citation_delta(user, ref, result.get("citation_copy"))
    else:
        copy = "citation_copy" not in result
    repairs = targets and copy and all(e["usable"] for e in edit_grades.values())
    complete = execution and contract and verified and (extraction is None or extraction["complete"])
    matched = actual == expected
    strict = complete and science and supported and matched and objections and repairs
    row = {"expected": expected, "actual": actual, "matched": matched, "execution": execution,
           "contract": contract, "verified": verified, "complete": complete, "extraction": extraction,
           "science": science, "grounded": supported, "adjudication": objections, "targets": targets,
           "citation_copy": copy, "edits": edit_grades, "unused_drafts": unused, "repair_ok": repairs, "strict": strict,
           "basis": grade["basis"], "required": required(ref)}
    if direct_review:
        auxiliary = grade.get("auxiliary_errors")
        if (any(type(grade.get(k)) is not bool for k in ("educational", "faithful"))
                or not isinstance(auxiliary, list) or not all(isinstance(s, str) and s.strip() for s in auxiliary)):
            raise ValueError("grade teaching, recording fidelity and auxiliary errors separately")
        faithful = grade["faithful"] and direct.faithful(record)
        row.update(educational=grade["educational"], faithful=faithful, auxiliary_errors=auxiliary,
                   unnecessary=grade["unnecessary"], strict=strict and grade["educational"] and faithful)
    if ref.get("topic") == "15":
        row["disagreement"] = evidence_disagreement(check_packet(user), result)
    return row


def in_role_order(record):
    """Canonical JSON sorts keys. Reconstruct the recorded traversal without reordering any arrays."""
    roles, result = record["roles"], record["result"]
    checked = result["checked"]
    tasks = checked["tasks"]
    if len(roles) != len(tasks) or set(roles) != tasks.keys():
        raise ValueError("checked tasks differ from the recorded roles")
    ordered = {**checked, "tasks": {role: tasks[role] for role in roles}}
    return {**record, "result": {**result, "checked": ordered}}


def check_ordered(config, users, records):
    """Rebuild the presented primaries from the original briefs, independently of the live job map."""
    screen = config["stage"] == "applications"
    suite = "applications" if screen else config["suite"]
    views = {case: direct.adjacent(user) for case, user in users.items()}
    jobs, roles = direct.jobs_for(views, applications_only=screen)
    if (config["arm"] != direct.ARM or config["presentation"] != "adjacent"
            or config["jobs_sha256"] != direct.JOBS[suite] or roles != config["roles"]
            or digest(views) != config["presented_messages_sha256"]
            or not digest(jobs) == config["presented_jobs_sha256"] == direct.ADJACENT_JOBS[suite]):
        raise ValueError("changed ordered workload")
    for name, record in records.items():
        case = name.removeprefix("citation-")
        view = views[case]
        subset = jobs
        if name.startswith("citation-"):
            view = direct.adjacent(records[case]["result"]["citation_copy"])
            subset, _ = direct.jobs_for({case: view})
        if record["case"] != case or record["presented_sha256"] != digest(view):
            raise ValueError("changed presented packet")
        for role in roles[case]:
            job = subset[f"{case}.{role}"]
            request = body(job["input"], schema=job["schema"], seed=config["seed"])
            if record["calls"][role]["request_sha256"] != digest(request):
                raise ValueError("changed ordered primary request")


def evaluate(study, users, key, grades):
    """A rereview is a separate, fresh acceptance obligation and never alters the original outcome."""
    config = study["config"]
    records = study["records"]
    direct_review = config.get("arm") == direct.ARM
    if direct_review:
        records = {name: in_role_order(row) for name, row in records.items()}
    if (grades["study_sha256"] != digest(study) or not grades["grader"].strip()
            or grades["reviews"].keys() != records.keys() or digest(users) != config["messages_sha256"]
            or digest(key) != config["key_sha256"] or users.keys() != key.keys()):
        raise ValueError("independent grades require the exact study, briefs and frozen key")
    matrix = config["suite"] == "premises"
    if matrix:
        if (not direct_review or config.get("protocol") != "DirectDiagnostic/1"
                or config.get("qualification_credit") != 0 or config["stage"] != "applications"
                or config["seed"] not in (437, 1437) or config.get("block") != f"premises-{config['seed']}"
                or config["citation_rereview"] or config["write_single"]):
            raise ValueError("the application matrix belongs exclusively to the diagnostic")
        n_accept, n_material, n_citation, primary = 8, 8, 0, 16
    else:
        n_accept, n_material, n_citation, primary = COUNTS[config["suite"]]
    if "presentation" in config:
        check_ordered(config, users, records)
    if direct_review:
        if config["stage"] == "applications":
            if (config["suite"] not in {"controls", "premises"}
                    or any(records[k]["roles"] != ["applications"] for k in users)):
                raise ValueError("wrong application screen")
            primary = 16 if matrix else 2
        if any(record["roles"] != config["roles"][record["case"]] for record in records.values()):
            raise ValueError("responsibility changed")
    if (len(users) != n_accept + n_material + n_citation or list(users) != config["case_order"]
            or sum(len(records[k]["roles"]) for k in users) != primary):
        raise ValueError("partial suite or changed order")
    outcomes = {}
    used = set()
    for case, user in users.items():
        record = records[case]
        ref = key[case]
        outcome = score_record(user, ref, record, grades["reviews"][case], direct_review=direct_review)
        used.add(case)
        label = "citation-" + case
        needed = config["citation_rereview"] and ref["expected"] == "citation_repair"
        if label in records:
            if not config["citation_rereview"]:
                raise ValueError("unexpected citation rereview")
            revised = score_record(record["result"]["citation_copy"], {"expected": "accept"},
                                    records[label], grades["reviews"][label], direct_review=direct_review)
            used.add(label)
            outcome["rereview"] = revised
            outcome["strict"] &= needed and revised["strict"] and "bundle" in record["result"]
        elif needed:
            outcome["strict"] = False
        outcomes[case] = outcome
    if used != records.keys():
        raise ValueError("unexpected record outside the frozen inventory")
    rows = list(outcomes.values())
    summary = {field: sum(r[field] for r in rows) for field in (
        "matched", "execution", "contract", "verified", "complete", "science", "grounded", "targets", "strict")}
    if direct_review:
        summary.update({field: sum(r[field] for r in rows) for field in ("educational", "faithful", "unnecessary")})
        summary["auxiliary_errors"] = sum(len(r["auxiliary_errors"]) for r in rows)
    summary.update(cases=len(rows), decisions=dict(Counter(r["actual"] for r in rows)),
                   false_accepts=sum(r["expected"] != "accept" and r["actual"] == "accept" for r in rows),
                   valid_accepted=sum(r["expected"] == "accept" and r["strict"] for r in rows),
                   sufficient_material=sum(r["expected"] == "material_correction" and r["strict"] for r in rows),
                   sufficient_citation=sum(r["expected"] == "citation_repair" and r["strict"] for r in rows))
    clean = ((summary["valid_accepted"], summary["sufficient_material"], summary["sufficient_citation"])
             == (n_accept, n_material, n_citation) and summary["strict"] == len(rows))
    result = {"run": study["run"], "study_sha256": digest(study), "grading_sha256": digest(grades),
              "grader": grades["grader"], "summary": summary, "outcomes": outcomes}
    if config.get("protocol") == "DirectDiagnostic/1":
        return {**result, "qualification_credit": 0, "all_strict": clean}
    return {**result, "clean": clean}
