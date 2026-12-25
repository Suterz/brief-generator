"""Descriptive analysis only. The strict outcomes come unchanged from the frozen scorer."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json

from analysis.diagnostic_grades import PIN, inventory, raw_final, score_block, store
from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts.research_q8_crossover import CASES
from scripts.research_q8_diagnostic_baseline import REPORT
from scripts.research_q8_diagnostic_inventory import BLOCKS, INVENTORY
from scripts.research_q8_scoring import submitted_drafts


FULL = ("matched", "development", "historical")
MATRIX = ("premises-437", "premises-1437")
DECISIONS = ("accept", "material_correction", "citation_repair")
AXES = ("matched", "strict", "science", "educational", "grounded", "faithful", "execution",
        "contract", "verified", "complete", "targets", "repair_ok", "unnecessary")
SHADOW_REFERENCE = "q8-1214-direct-first-e70a4a0"
REFERENCE_FILES = {
    "study": "464f3b660d844df8f19a2aaa1cdeeb08197e95771a2d417ccc9cac1483b6f629",
    "grades": "49751af2a2d5cf086132bc6712da870ff0ca003fdff8eb1d96f764779a2b978a",
    "scores": "7bee9d105a240185e51c7e1851745548ecbfecb1bd462ebdb424afb45f0cd89d",
}


def proposals_and_roles(record, reading):
    result = record["result"]
    tasks = result["initial"]["tasks"]
    proposals, roles = [], {}
    for role in record["roles"]:
        grade = reading["roles"][role]
        entries = grade["findings"]
        for i, item in enumerate(entries):
            loc = item["location"]
            target = result["targets"].get(loc, {})
            submitted = json.loads(record["calls"][role]["final"])["findings"][i]
            if digest(submitted) != item["submitted_sha256"]:
                raise ValueError("proposal or submission order changed")
            if role == "bindings":
                kind = "citation"
                included = item["source"] in target.get("binding_additions", ())
            else:
                kind = "text"
                included = any(role in opt["roles"] and opt["text"] == submitted.get("replacement")
                               for opt in target.get("replacement_options", ()))
            proposals.append({"role": role, "index": i, "kind": kind, "included": included,
                              **{k: item[k] for k in ("location", "source", "warranted", "quality", "harmful")}})
        call = record["calls"][role]
        unnecessary = any(not p["warranted"] for p in entries)
        roles[role] = {
            "science": grade["science"], "submitted": grade["submitted"], "unnecessary": unnecessary,
            "premises": grade["premises"], "evidence": grade["evidence"], "compatible": grade["compatible"],
            "grounded": all(grade[k] for k in ("premises", "evidence", "compatible")) and not unnecessary,
            "faithful": grade["faithful"] and grade["fields"]["exact"],
            "retained": grade["fields"]["retained"], "verified": tasks[role]["verified"],
            "execution": call["execution"], "contract": call["contract"], "auxiliary": len(grade["auxiliary_errors"]),
            "protocol_error": tasks[role].get("protocol_error"), "request_sha256": call["request_sha256"],
        }
    complete = submitted_drafts(record)
    counted = sum(p["kind"] == "text" for p in proposals)
    if len(complete) > counted or len(record["unused_drafts"]) > sum(
            not p["included"] and p["kind"] == "text" for p in proposals):
        raise ValueError("lost a submitted or excluded draft")
    return proposals, roles


def locations(result, score, proposals, roles):
    """Report exact explicit coverage separately from propagated bindings and whole-case success."""
    want = score["required"]
    edits = {}
    for loc, edit in score["edits"].items():
        target = result["targets"][loc]
        expected = (loc in want and target["kind"] == score["expected"]
                    and target["binding_additions"] == want[loc])
        edits[loc] = {**{k: edit[k] for k in ("method", "quality", "harmful", "usable")},
                      "kind": target["kind"], "expected": expected, "owners": sorted(
                          {finding["role"] for finding in target["findings"]})}
    coverage = {}
    for loc, refs in want.items():
        matches = [p for p in proposals if p["location"] == loc and (
            (p["kind"] == "text" and not refs) or (p["kind"] == "citation" and p["source"] in refs))]
        sufficient = [p for p in matches if p["quality"] == "sufficient" and roles[p["role"]]["verified"]]
        explicit = edits.get(loc, {}).get("expected", False)
        coverage[loc] = {"sources": refs, "submitted": bool(matches), "verified_sufficient": bool(sufficient),
                         "explicit": explicit, "usable": bool(explicit and edits[loc]["usable"])}
    return coverage, edits


def flags(score, result, proposals, edits, roles, reading):
    material, citation = DECISIONS[1:]
    expected, actual = score["expected"], score["actual"]
    binding_gap = expected == citation and (not score["targets"] or not score["citation_copy"]
                                            or not score["repair_ok"])
    invalid_record = (any(r["execution"] and (r["contract"] != "pass" or not r["verified"]) for r in roles.values())
                      or bool(result.get("validation_error")) or bool(result.get("citation_error"))
                      or any(e["method"] == "writer" and not e["verified"] and reading["writers"][e["label"]][
                           "science"] != "incomplete" for e in result["edits"].values()))
    # Strict grounding and fidelity require every answer. Attribute a particular error
    # only to a submission that exists, even when an adjacent responsibility failed.
    answered = [r for r in roles.values() if r["execution"]] + [
        r for r in reading["writers"].values() if r["response_sha256"] is not None]
    recording_error = not score["faithful"] and (score["execution"] or any(
        not r["faithful"] or not r.get("fields", {}).get("exact", True) for r in answered))
    markers = {
        "scientific_error": any(r["science"] == "incorrect" for r in roles.values()),
        "writer_error": any(g["science"] == "incorrect" for g in reading["writers"].values()),
        "educational_gap": not score["educational"],
        "premise_error": any(not r["premises"] for r in answered),
        "incompatible_contrast": any(not r["compatible"] for r in answered),
        "false_material_acceptance": expected == material and actual == "accept",
        "harmful_proposal": any(p["harmful"] for p in proposals),
        "harmful_final_edit": any(e["harmful"] for e in edits.values()),
        "false_citation_acceptance": expected == citation and actual == "accept",
        "citation_gap": binding_gap,
        "unsupported_evidence": any(not r["evidence"] for r in answered),
        "unnecessary_finding": score["unnecessary"],
        "unnecessary_citation": any(p["kind"] == "citation" and not p["warranted"] for p in proposals),
        "unnecessary_text": any(p["kind"] == "text" and not p["warranted"] for p in proposals),
        "valid_intervention": expected == "accept" and actual in {material, citation},
        "inadequate_draft": any(p["kind"] == "text" and p["warranted"] and p["quality"] != "sufficient"
                                for p in proposals),
        "inadequate_final_text": any(e["kind"] == material and e["expected"] and not e["usable"] for e in edits.values()),
        "missing_material_target": expected == material and any(not edits.get(loc, {}).get("expected")
                                                               for loc in score["required"]),
        "citation_copy_rejected": "rereview" in score and not score["rereview"]["strict"],
        "citation_copy_failed": bool(result.get("citation_error")),
        "unresolved": actual == "withhold", "incomplete": actual == "incomplete",
        "structural_failure": invalid_record or (score["execution"] and not score["complete"]),
        "execution_failure": not score["execution"], "recording_failure": recording_error,
        "auxiliary_inaccuracy": bool(score["auxiliary_errors"]),
    }
    return [name for name, present in markers.items() if present]


def row(block, position, name, user, key, record, grade, score):
    packet = json.loads(user["content"])
    result = record["result"]
    proposals, roles = proposals_and_roles(record, grade)
    coverage, edits = locations(result, score, proposals, roles)
    worked = [k for k in ("example", "transfer") if packet["complete_brief"][k] is not None]
    return {
        "block": block, "position": position, "name": name, "case_id": f"{block}/{name}",
        "brief_sha256": digest(user), "question": packet["original_request"]["question"],
        "subject": key.get("subject", key.get("topic")), "family": key.get("category", "historical"),
        "variant": key.get("variant"), "application": "+".join(worked) or "none",
        **{k: score[k] for k in ("expected", "actual", *AXES)},
        "roles": roles, "proposals": proposals, "required": coverage, "edits": edits,
        "flags": flags(score, result, proposals, edits, roles, grade),
        "auxiliary": len(score["auxiliary_errors"]), "citation_copy": score["citation_copy"],
        **({"citation_error": result["citation_error"]} if result.get("citation_error") else {}),
        "rereview_strict": score.get("rereview", {}).get("strict"), "disagreement": score.get("disagreement"),
        "calls": len(record["calls"]), "writer_count": len(grade["writers"]),
    }


def counts(rows, field):
    return dict(Counter(r[field] for r in rows))


def summary(rows):
    by_role = defaultdict(list)
    for r in rows:
        for role, value in r["roles"].items():
            by_role[role].append(value)
    calls = [item for group in by_role.values() for item in group]
    actions = [p for r in rows for p in r["proposals"]]
    edits = [e for r in rows for e in r["edits"].values()]
    result = {"cases": len(rows), "strict": sum(r["strict"] for r in rows),
              "axes": {k: sum(r[k] for r in rows) for k in AXES}, "decisions": counts(rows, "actual"),
              "issues": dict(Counter(f for r in rows for f in r["flags"])),
              "auxiliary_errors": sum(r["auxiliary"] for r in rows), "primary": len(calls),
              "distinct_requests": len({r["request_sha256"] for r in calls}),
              "writers": sum(r["writer_count"] for r in rows), "science": counts(calls, "science"),
              "by_expected": {}, "roles": {}, "submitted": {}, "edits": {}}
    for exp in DECISIONS:
        group = [r for r in rows if r["expected"] == exp]
        locs = [v for r in group for v in r["required"].values()]
        result["by_expected"][exp] = {
            "n": len(group), "actual": counts(group, "actual"), "strict": sum(r["strict"] for r in group),
            "locations": len(locs), **{k: sum(loc[k] for loc in locs) for k in
                                       ("submitted", "verified_sufficient", "explicit", "usable")},
            "sufficient_lost": sum(loc["verified_sufficient"] and not loc["explicit"] for loc in locs)}
    for role, group in by_role.items():
        result["roles"][role] = {"n": len(group), "science": counts(group, "science"),
                                 "answers": counts(group, "submitted"),
                                 **{k: sum(r[k] for r in group) for k in ("grounded", "faithful", "verified", "retained",
                                                                         "execution", "unnecessary", "auxiliary")}}
    for k in ("text", "citation"):
        group = [p for p in actions if p["kind"] == k]
        result["submitted"][k] = {"n": len(group), "quality": counts(group, "quality"),
                                  "excluded": sum(not p["included"] for p in group),
                                  "unnecessary": sum(not p["warranted"] for p in group),
                                  "harmful": sum(p["harmful"] for p in group)}
    for k in ("sole", "writer", "attachment"):
        group = [e for e in edits if e["method"] == k]
        result["edits"][k] = {"n": len(group), "quality": counts(group, "quality"),
                              "harmful": sum(e["harmful"] for e in group)}
    return result


def describe(block, data):
    study, users, key, grades, scores = data
    rows, copies = [], []
    for position, (case, user) in enumerate(users.items(), 1):
        original = scores["outcomes"][case]
        for name in (case, "citation-" + case):
            if name not in study["records"]:
                continue
            if case == name:
                target, msg, outcome = rows, user, original
            else:
                target, msg, outcome = copies, study["records"][case]["result"]["citation_copy"], original["rereview"]
            target.append(row(block, position, name, msg, key[case], study["records"][name],
                              grades["reviews"][name], outcome))
    totals = summary(rows)
    if (any(totals["axes"][k] != v for k, v in scores["summary"].items() if k in AXES)
            or totals["decisions"] != scores["summary"]["decisions"]
            or totals["auxiliary_errors"] != scores["summary"]["auxiliary_errors"]
            or sum(r["calls"] for r in rows + copies) != len(study["order"])
            or len(rows) + len(copies) != len(study["records"])):
        raise ValueError("diagnostic summary disagrees with frozen scores or realized calls")
    return {"block": block, "scores_sha256": digest(scores), "originals": rows, "summary": totals,
            "copies": copies, "copy_summary": summary(copies)}


def group_results(rows, field):
    groups = defaultdict(list)
    for r in rows:
        groups[r[field]].append(r)
    return {name: {"cases": len(group), "strict": sum(r["strict"] for r in group),
                   "matched": sum(r["matched"] for r in group), "science": sum(r["science"] for r in group),
                   "failures": [r["case_id"] for r in group if not r["strict"]]} for name, group in groups.items()}


def distinct_first(rows):
    unique, repeats, questions = {}, [], defaultdict(list)
    for r in rows:
        identity = r["brief_sha256"]
        if identity in unique:
            earlier = unique[identity]
            if earlier["expected"] != r["expected"] or earlier["question"] != r["question"]:
                raise ValueError("aliased cases have inconsistent labels")
            repeats.append([earlier["case_id"], r["case_id"]])
            continue
        unique[identity] = r
        questions[r["question"]].append(r)
    paired, singles = [], []
    for question, group in questions.items():
        positive, = (r for r in group if r["expected"] == "accept")
        if len(group) == 1:
            singles.append(positive)
        else:
            defect, = (r for r in group if r["expected"] != "accept")
            paired.append({"question": question, "valid": positive["case_id"], "defect": defect["case_id"],
                           "kind": defect["expected"], "valid_pass": positive["strict"], "defect_pass": defect["strict"],
                           "both": positive["strict"] and defect["strict"]})
    return list(unique.values()), repeats, paired, singles


def binding_choices(row, request):
    """Check what the issued response schema allowed, separately from the scientific grade."""
    user = request["messages"][1]
    if digest(request) != row["roles"]["bindings"]["request_sha256"] or digest(user) != row["brief_sha256"]:
        raise ValueError("binding request or packet changed")
    packet = json.loads(user["content"])
    sources = {s["id"] for s in packet["retained_excerpts"]}
    available = {(loc, src) for loc, refs in packet["citation_map"].items()
                 for src in sources - set().union(*refs.values())}
    fields = request["response_format"]["json_schema"]["schema"]["properties"]
    findings = fields["findings"]
    allowed = findings["items"]["properties"]
    if (bool(available) != (findings.get("maxItems") != 0) or fields["unresolved"]["maxItems"] != 1
            or {loc for loc, _ in available} != set(allowed["location"].get("enum", ()))
            or {src for _, src in available} != set(allowed["source"].get("enum", ()))):
        raise ValueError("binding schema disagrees with the available locations or sources")
    needed = {(loc, src) for loc, item in row["required"].items() for src in item["sources"]}
    if not needed <= available:
        raise ValueError("required attachment unavailable in the original packet")
    return len(available)


def responsibilities(rows, requests):
    """Descriptive counts for distinct original briefs. Keep overlaps and rejected actions visible."""
    choices, groups, targets = {}, defaultdict(list), defaultdict(list)
    for r in rows:
        label = r["name"].replace("/", ".") + ".bindings"
        n = binding_choices(r, requests[r["block"]][label])
        choices[r["case_id"]] = n
        group = "required" if r["expected"] == "citation_repair" else "available" if n else "none"
        groups[group].append(r["roles"]["bindings"])
        if r["expected"] != "material_correction":
            continue
        for loc, change in r["required"].items():
            owners = tuple(sorted({p["role"] for p in r["proposals"] if p["kind"] == "text" and p["location"] == loc}))
            targets[owners].append((r, loc, change))
    return {
        "possible_attachments": choices,
        "bindings": {k: {"cases": len(group), "science": counts(group, "science"),
                         "submitted": counts(group, "submitted"), "verified": sum(v["verified"] for v in group),
                         "unnecessary": sum(v["unnecessary"] for v in group)}
                     for k, group in groups.items()},
        "material": [{"submitters": list(owners), "locations": len(group),
                      "verified_sufficient": sum(c["verified_sufficient"] for _, _, c in group),
                      "writer": sum(r["edits"].get(loc, {}).get("method") == "writer" for r, loc, _ in group),
                      "usable": sum(c["usable"] for _, _, c in group)}
                     for owners, group in sorted(targets.items())],
    }


def shadow_reference(archive):
    """Decode only the two retained control objects in each authenticated, canonical archive."""
    folder = archive / "reports-1214" / SHADOW_REFERENCE
    selected = []
    for file, pin in REFERENCE_FILES.items():
        path = folder / (file + ".json")
        if sha(path) != pin:
            raise ValueError("archived control reference changed")
        text, rows = path.read_text(), {}
        for case in CASES:
            marker = json.dumps(case) + ":{"
            if text.count(marker) != 1:
                raise ValueError("ambiguous shadow record")
            rows[case], _ = json.JSONDecoder().raw_decode(text, text.index(marker) + len(marker) - 1)
        selected.append(rows)
    return tuple(selected)


def repeat_set(name, before, after, *, same_request):
    """Compare only identical user packets. Report identity of text separately from scientific stability."""
    first, first_grades, first_scores = before
    second, next_grades, next_scores = after
    original = {record["user_sha256"]: case for case, record in first.items()}
    matches = []
    for case, record in second.items():
        old = original.get(record["user_sha256"])
        if old is None:
            continue
        previous = first[old]
        if previous["roles"] != record["roles"]:
            raise ValueError("different roles across repeats")
        roles = {}
        for role in record["roles"]:
            a, b = previous["calls"][role], record["calls"][role]
            if (a["raw_id"] == b["raw_id"] or (a["request_sha256"] == b["request_sha256"]) != same_request
                    or any(a[k] != b[k] for k in ("model_sha256", "rendered_sha256", "token_ids_sha256"))):
                raise ValueError("unmatched repeat or reused completion")
            science = [first_grades[old]["roles"][role]["science"], next_grades[case]["roles"][role]["science"]]
            tasks = [r["result"]["initial"]["tasks"][role] for r in (previous, record)]
            targets = [[(v["kind"], v.get("location"), v.get("source")) for v in t["findings"]] for t in tasks]
            # A validation error can erase a proposed location from both operational records.
            # Count raw actions separately, retaining multiplicity, intent and optional sources.
            submissions = [raw_final(call) for call in (a, b)]
            same_intent = submissions[0][1] == submissions[1][1] != "incomplete"
            raw_targets = [Counter((v["location"], v.get("source")) for v in items)
                           for _, _, items in submissions]
            locations = [Counter(v["location"] for v in items) for _, _, items in submissions]
            roles[role] = {"science": science, "same_final": a["final_sha256"] == b["final_sha256"],
                           "same_reasoning": a["reasoning_sha256"] == b["reasoning_sha256"],
                           "same_science": science[0] == science[1], "execution": [a["execution"], b["execution"]],
                           "same_submitted_locations": same_intent and locations[0] == locations[1],
                           "same_submitted_targets": same_intent and raw_targets[0] == raw_targets[1],
                           "same_targets": sorted(targets[0]) == sorted(targets[1]),
                           "verified": [t["verified"] for t in tasks],
                           "responses": [a["response_sha256"], b["response_sha256"]]}
        scores = first_scores[old], next_scores[case]
        matches.append({"before": old, "after": case, "roles": roles, "strict": [s["strict"] for s in scores],
                        "actual": [s["actual"] for s in scores], "same_disposition": scores[0]["actual"] == scores[1]["actual"],
                        "same_strict": scores[0]["strict"] == scores[1]["strict"]})
    all_roles = [v for r in matches for v in r["roles"].values()]
    return {"comparison": name, "same_request": same_request, "cases": len(matches), "calls": len(all_roles),
            **{k: sum(r[k] for r in all_roles) for k in ("same_science", "same_submitted_locations",
                 "same_submitted_targets", "same_targets", "same_final", "same_reasoning")},
            **{k: sum(r[k] for r in matches) for k in ("same_disposition", "same_strict")}, "pairs": matches}


def select_originals(data):
    study, users, _, grades, scores = data
    return ({k: study["records"][k] for k in users}, {k: grades["reviews"][k] for k in users}, scores["outcomes"])


def contrasts(matrix):
    """Keep paired reading, target coverage and strict success separate in each subject and seed."""
    groups = defaultdict(dict)
    for row in matrix:
        group = groups[row["block"], row["subject"]]
        variant = row["variant"]
        if variant in group or row["block"] not in MATRIX or set(row["roles"]) != {"applications"}:
            raise ValueError("invalid application contrast")
        role = row["roles"]["applications"]
        group[variant] = {"case": row["case_id"], "strict": row["strict"], "science": role["science"],
                          "matched": row["matched"], "submitted": role["submitted"], "recorded": row["actual"],
                          "required_finding_submitted": any(p["location"] in row["required"] for p in row["proposals"]),
                          "unnecessary": row["unnecessary"], "repair_ok": row["repair_ok"]}
    pairs = []
    counts = {}
    for (block, subject), group in groups.items():
        if group.keys() != {"implicit", "explicit", "fixed", "conditional"}:
            raise ValueError("missing variant")
        pairs.append({"block": block, "subject": subject, "results": group})
    for a, b in (("implicit", "explicit"), ("fixed", "conditional")):
        for field in ("science", "strict", "matched"):
            outcomes = Counter()
            for group in groups.values():
                x, y = [group[v][field] == "correct" if field == "science" else group[v][field] for v in (a, b)]
                outcomes["both" if x and y else a if x else b if y else "neither"] += 1
            counts[f"{a}_{b}_{field}"] = dict(outcomes)
    return {"by_seed_and_subject": pairs, "passed": counts}


def consolidated(archive, panels, data):
    rows = [r for b in FULL for r in panels[b]["originals"]]
    initial, repetitions, pairs, singles = distinct_first(rows)
    without_shadows = [r for r in initial if r["name"] not in CASES]
    matrix = [r for b in MATRIX for r in panels[b]["originals"]]
    first_seed = panels[MATRIX[0]]["originals"]
    population = summary(initial)
    duties = responsibilities(initial, {b: read(archive / "reports-1214" / INVENTORY / b / "requests.json")
                                        for b in FULL})
    comparisons = [
        repeat_set("shadows", shadow_reference(archive), select_originals(data["matched"]), same_request=True),
        repeat_set("doorway", select_originals(data["matched"]), select_originals(data["historical"]), same_request=True),
        repeat_set("cross-topic", *(select_originals(data[b]) for b in MATRIX), same_request=False),
    ]
    if ((len(rows), len(initial), len(without_shadows), len(pairs), len(singles), len(matrix)) != (91, 89, 87, 32, 25, 32)
            or [r["calls"] for r in comparisons] != [8, 6, 16] or population["distinct_requests"] != 283
            or [population["by_expected"][k]["locations"] for k in DECISIONS] != [0, 31, 8]
            or len(duties["possible_attachments"]) != 89
            or sum(r["locations"] for r in duties["material"]) != 31):
        raise ValueError("unexpected populations or matched comparisons")
    return {"pin": PIN, "qualification_credit": 0, "panels": {k: digest(v) for k, v in panels.items()},
            "occurrences": summary(rows), "distinct_first": population, "without_shadows": summary(without_shadows),
            "distinct_ids": [r["case_id"] for r in initial], "repeated_ids": repetitions, "pairs": pairs,
            "unpaired_valid": summary(singles), "by_family": group_results(initial, "family"),
            "by_application": group_results(initial, "application"), "repeatability": comparisons,
            "responsibilities": duties,
            "matrix": {"all": summary(matrix), "first_seed": summary(first_seed), "contrasts": contrasts(matrix),
                       "variant": group_results(matrix, "variant"), "subject": group_results(matrix, "subject"),
                       "format": group_results(matrix, "application")}}


def analyze(archive, *, block=None, write=False):
    manifest = inventory(archive)
    root = archive / "reports-1214" / REPORT
    panels, data = {}, {}
    for name in [block] if block else BLOCKS:
        data[name] = score_block(archive, name, manifest)
        panels[name] = describe(name, data[name])
        store(root / name / "outcomes.json", panels[name], write)
    if block:
        return panels[block]
    report = consolidated(archive, panels, data)
    store(root / "outcomes.json", report, write)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--block", choices=BLOCKS)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = analyze(args.archive, block=args.block, write=args.write)
    print(digest(report), report["summary" if args.block else "distinct_first"])


if __name__ == "__main__":
    main()
