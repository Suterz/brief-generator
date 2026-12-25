"""Trace submitted findings to their recorded actions, without changing a single disposition."""
from collections import Counter
import json

from analysis.diagnostic_grades import raw_final
from briefgen.contracts import canonical, digest
from scripts.research_q8_direct import finding
from scripts.research_q8_plain import claims


def findings(panel, data):
    """Recheck even the items following the parser's first error. Never recombine the results."""
    study, users, _, grades, _ = data
    rows = []
    for case in [*panel["originals"], *panel["copies"]]:
        name = case["name"]
        record = study["records"][name]
        grade = grades["reviews"][name]
        user = users[name] if name in users else study["records"][record["case"]]["result"]["citation_copy"]
        if digest(user) != case["brief_sha256"] or record["user_sha256"] != digest(user):
            raise ValueError("finding belongs to a different brief")
        packet = json.loads(user["content"])
        original = claims(packet)
        outcome = record["result"]
        tasks = outcome["initial"]["tasks"]
        blocked = ",".join(r for r in record["roles"] if not tasks[r]["verified"])
        proposals = {(p["role"], p["index"]): p for p in case["proposals"]}
        if len(proposals) != len(case["proposals"]):
            raise ValueError("duplicate submission index")
        for role in record["roles"]:
            task = tasks[role]
            answer = record["calls"][role]
            _, _, items = raw_final(answer)
            reading = grade["roles"][role]
            witnesses = iter(reading["fields"]["witnesses"])
            for i, (item, g) in enumerate(zip(items, reading["findings"], strict=True)):
                p = proposals.pop((role, i))
                loc, source = item["location"], item.get("source")
                if (loc != p["location"] or source != p["source"] or digest(item) != g["submitted_sha256"]
                        or g["quality"] != p["quality"]):
                    raise ValueError("finding changed after grading")
                witness = next(witnesses) if "source_quote" in item else {}
                if witness and (witness["submitted"] != item["source_quote"]
                                or (witness["location"], witness["source"]) != (loc, source)):
                    raise ValueError("misassigned witness")
                error = None
                try:
                    fields = finding(item, role, packet)
                except (ValueError, KeyError) as exc:
                    error = str(exc)
                recorded = i < len(task["findings"])
                if recorded and (error or canonical(fields) != canonical(task["findings"][i])):
                    raise ValueError("operational finding differs from submitted fields")
                if (task["verified"] and not recorded) or (p["included"] and not task["verified"]):
                    raise ValueError("unverified inclusion or unrecorded verified finding")
                edit = outcome["edits"].get(loc, {}) if p["included"] else {}
                if p["included"]:
                    route = edit["method"]
                elif error:
                    route = "item_error"
                elif not task["verified"]:
                    route = "role_rejected"
                else:
                    route = "combined_review"
                bound = set().union(*packet["citation_map"].get(loc, {}).values())
                draft = item.get("replacement")
                rows.append({
                    "block": panel["block"], "case": name, "position": case["position"],
                    "copy": name not in users, "expected": case["expected"], "actual": case["actual"],
                    "role": role, "finding": i + 1, "kind": p["kind"], "location": loc, "source": source,
                    "source_bound": source in bound if source else None,
                    "witness_offsets": json.dumps(witness["offsets"]) if witness.get("offsets") else None,
                    "unchanged_draft": draft.strip() == original[loc].strip() if draft and loc in original else None,
                    "item_error": error, "parsed": recorded, "role_verified": task["verified"],
                    "role_error": task.get("protocol_error"), "unverified_roles": blocked,
                    "target_error": outcome.get("validation_error"), "copy_error": outcome.get("citation_error"),
                    "route": route, "warranted": g["warranted"], "quality": g["quality"], "harmful": g["harmful"],
                    "final_quality": grade["edits"][loc]["quality"] if edit else None,
                    "response_sha256": answer["response_sha256"], "finding_sha256": g["submitted_sha256"],
                    "reason": item["reason"], "source_quote": item.get("source_quote"), "original": original.get(loc),
                    "draft": draft, "assessment": g["basis"], "final_text": edit.get("replacement"),
                    "writer": edit.get("label"),
                })
            if next(witnesses, None) is not None:
                raise ValueError("extra witness")
        if proposals:
            raise ValueError("proposal missing from the submitted answers")
    expected = sum(g["n"] for summary in (panel["summary"], panel["copy_summary"])
                   for g in summary["submitted"].values())
    if len(rows) != expected:
        raise ValueError("missing or repeated submitted finding")
    return rows


def flow(rows):
    """Count proposals. A writer may have received more than one proposal per target."""
    counts = Counter((r["block"], r["copy"], r["kind"], r["route"]) for r in rows)
    groups = list(dict.fromkeys(key[:3] for key in counts))
    routes = ["item_error", "role_rejected", "combined_review", "sole", "writer", "attachment"]
    totals = [[block, copy, kind, *(counts[block, copy, kind, route] for route in routes)]
              for block, copy, kind in groups]
    if sum(sum(row[3:]) for row in totals) != len(rows):
        raise ValueError("unknown finding route")
    return totals
