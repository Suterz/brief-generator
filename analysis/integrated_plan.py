"""Can research questions stay with the job while review sees the caller and all the teaching?

Offline accounting only. No new dispatch mode or grades. Use the packet
system message and response schema verbatim for all three token counts.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path

from analysis.integrated_controls import TOPICS, adjustments
from analysis.integrated_research import FILES, trace
from analysis.integrated_revisions import authenticated_key, fixture_answer, historical_edits
from analysis.integrated_support_assessment import LAYOUT, SUPPORT, authored
from briefgen.contracts import ASSIGNMENT, REQUEST, digest, index, read, validate
from briefgen.review_bundle import bind
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import decide, messages, schema_for
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_benchmark_scope import check_active_request
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import first_write


def split(data):
    """Partition a copy of a review input. Keep the plan and its own links together."""
    lesson = deepcopy(data)
    plan = validate(ASSIGNMENT, lesson.pop("assignment"))
    if plan["clarification"] is not None:
        raise ValueError("a clarification requires caller input before review")
    requirements = index(plan["requirements"])
    links = {k: row.pop("requirements") for k, row in index(lesson["complete_brief"]["facts"]).items()}
    if any(set(ids) - requirements.keys() for ids in links.values()):
        raise ValueError("fact linked to an unknown research question")
    return lesson, {"assignment": plan, "links": links}


def restore(lesson, archived):
    original = deepcopy(lesson)
    original["assignment"] = archived["assignment"]
    facts = index(original["complete_brief"]["facts"])
    if facts.keys() != archived["links"].keys():
        raise ValueError("different fact IDs")
    for k, fact in facts.items():
        fact["requirements"] = archived["links"][k]
    return original


def measure(rev, tokenizer):
    pair = messages(rev, packet_evidence=True)
    check_active_request(pair)
    data = json.loads(pair[1]["content"])
    lesson, archived = split(data)
    if (restore(lesson, archived) != data or digest(rev.packet) != rev.revision
            or list(lesson["locations"]) != list(rev.targets)
            or any(lesson[k] != rev.packet[k] for k in ("original_request", "material_roles",
                                                       "retained_excerpts", "checked_calculations"))
            or lesson.get("web_sources") != rev.packet.get("web_sources")):
        raise ValueError("different caller, evidence or lesson")

    def render(obj):
        user = {"role": "user", "content": json.dumps(obj, ensure_ascii=False, separators=(",", ":"))}
        check_active_request([user])
        wire = study.body([pair[0], user], schema=schema_for(rev, packet_evidence=True))
        return {"request_sha256": digest(wire), **study.offline_render(tokenizer, wire)}

    plan, links = archived["assignment"], archived["links"]
    ids = {i for seq in links.values() for i in seq}
    return {"revision": rev.revision, "assignment": digest(plan), "caller": digest(data["original_request"]),
            "archived": digest(archived), "lesson": digest(lesson),
            "counts": {"questions": len(plan["requirements"]), "searches": len(plan["searches"]),
                       "links": sum(map(len, links.values())), "unlinked": len(plan["requirements"]) - len(ids),
                       "locations": len(rev.targets), "hints": len(rev.local), "roles": len(lesson["material_roles"]),
                       "passages": len(lesson["retained_excerpts"]), "web_sources": len(lesson.get("web_sources", {})),
                       "calculations": len(lesson["checked_calculations"])},
            "packet": render(data), "without_assignment": render({k: v for k, v in data.items() if k != "assignment"}),
            "without_plan": render(lesson)}


def contrasts(rev, question):
    """Put the same extra question in the research plan or in the caller's scope."""
    original = json.loads(messages(rev, packet_evidence=True)[1]["content"])
    plan = deepcopy(original)
    plan["assignment"]["requirements"][-1]["question"] = question
    caller = deepcopy(original)
    caller["original_request"]["scope"].append(question)
    validate(REQUEST, caller["original_request"])
    views = {}
    for key, data in [("original", original), ("plan", plan), ("caller", caller)]:
        lesson, saved = split(data)
        views[key] = {"full": digest(data), "lesson": digest(lesson), "archived": digest(saved)}
    if (len({v["full"] for v in views.values()}) != 3 or views["original"]["lesson"] != views["plan"]["lesson"]
            or views["caller"]["lesson"] == views["plan"]["lesson"]
            or views["caller"]["archived"] != views["original"]["archived"]):
        raise ValueError("research and caller contrasts were not separated")
    return views


def compare(archive, tokenizer):
    root, manifest, _ = study.baseline(archive)
    reports = root.parent
    earlier = read(reports / "integrated-packet-layout-v1.json")
    source = reports / "integrated-research-v1/inputs"
    if digest(earlier) != LAYOUT or digest(index_files(source)) != FILES["inputs"]:
        raise ValueError("different archived plans or inputs")
    history = trace(archive, source)
    labels = authenticated_key(root, manifest, "historical")
    web = read(study.ACTIVE_MANIFEST)
    examples = {
        16: "Which block was printed first in this particular workshop run?",
        2: "At what load did this sheet first buckle during the classroom test?",
        11: "What are the individual values of the original observations?",
    }
    records, copies, handoffs, changes = {}, {}, {}, {}
    groups = defaultdict(list)
    for block, size in (("historical", 33), ("matched", 18), ("development", 40), ("premises-437", 16),
                        ("transfer", 26), ("support", 16)):
        positions = [(block, i) for i in range(1, size + 1)]
        if block == "support":
            cases = ((ref, rev) for ref, rev, _, _ in authored(reports / "integrated-support-v1", SUPPORT))
        elif block == "transfer":
            cases = study.authored(root, positions)
        else:
            cases = study.originals(root, manifest, positions)
        for ref, rev in cases:
            pos = ref["position"]
            key = f"{block}/{pos}"
            row = records[key] = measure(rev, tokenizer)
            groups[row["lesson"]].append(key)
            if block != "support" and row["packet"] != earlier["cases"][key]["original"]:
                raise ValueError("archived request does not match")
            if block != "historical":
                continue
            label = labels[ref["case"]]
            topic = label["topic"]
            plan = history["plans"][topic]
            if row["assignment"] != plan["assignment"] or row["caller"] != plan["request"]:
                raise ValueError("plan or task differs from the authenticated planning call")
            row["planner"] = history["calls"][topic + "/evaluate-01"]["utc"]
            if pos in examples:
                changes[key] = contrasts(rev, examples[pos])
            path = archive.parent / web[label["variant"]][topic]
            bundle = read(path / "bundle.json")
            if digest(bundle) != label["bundle_sha256"] or bind(bundle, path / "retrieval").revision != rev.revision:
                raise ValueError("different historical input")
            actual = bind(bundle, path / "retrieval", packet_evidence=True)
            handoffs[key] = measure(actual, tokenizer)
            actions = adjustments(pos, rev) if pos in TOPICS else historical_edits(pos, rev)
            if actions:
                result = decide(rev, fixture_answer(actions), execution=True)
                copy = Revision(result["candidate"]["packet"])
                copies[str(pos)] = measure(copy, tokenizer)
                if copies[str(pos)]["packet"] != earlier["copies"][str(pos)]["original"]:
                    raise ValueError("changed control")
    if ((len(records), len(handoffs), len(copies), len(changes)) != (149, 33, 13, 3)
            or any(len({records[k]["revision"] for k in group}) > 1 for group in groups.values())):
        raise ValueError("incomplete or newly indistinguishable inputs")
    return {"code": sha(Path(__file__)), "archived_research": digest(history), "cases": records,
            "copies": copies, "web": handoffs, "contrasts": changes,
            "duplicates": [v for v in groups.values() if len(v) > 1],
            "science": [f"{b}/{i}" for b, i in study.PANELS["science"][2]], "qualification_credit": 0,
            "model_calls": 0, "interpretation": "Token counts at fixed policy. Input differences cannot establish "
                                              "whether a reviewer will recognize a necessary question."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("archive", "tokenizer", "out"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.archive, study.upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, report)
    if read(args.out) != report:
        raise ValueError("different plan analysis")
    print(digest(report), report["duplicates"])
    for group in ("cases", "science", "copies", "web"):
        values = ([report["cases"][k] for k in report["science"]] if group == "science"
                  else report[group].values())
        print(group, len(values), sum((Counter(row["counts"]) for row in values), Counter()),
              {key: sum(row[key]["tokens"] for row in values)
               for key in ("packet", "without_assignment", "without_plan")})
