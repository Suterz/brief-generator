"""Follow independently assessed science proposals to the next review input. No dispatch or new grades."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis import integrated_workload as workload
from analysis.integrated_revisions import authenticated_key
from briefgen.contracts import canonical, digest, read
from briefgen.review_bundle import bind, evaluate
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import decide, messages, schema_for
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_benchmark import make_bundle
from scripts.research_benchmark_scope import check_active_request
from scripts.research_q8_diagnostic_ledger import first_write


def proposals(rev, text, decision, reading, *, comparisons=False, packet_evidence=False):
    """Separate what an individual action can do from the fate of its whole transaction."""
    options = dict(comparisons=comparisons, execution=decision["execution"])
    if (digest(text) != reading["final_sha256"]
            or decide(rev, text, packet_evidence=packet_evidence, **options) != decision):
        raise ValueError("different submission or transaction")
    answer = json.loads(text)
    original_without_questions = decide(rev, canonical({**answer, "unresolved": []}).decode(),
                                        packet_evidence=packet_evidence, **options)
    actions = []
    for item, note, saved in zip(answer["findings"], reading["actions"], decision["items"], strict=True):
        loc = item["location"]
        if (note["location"] != loc or note["item_sha256"] != digest(item)
                or item != saved["submitted"] or "add_evidence" in item):
            raise ValueError("different action or evidence change")
        scope = rev.authorized(loc)
        actions.append({"location": loc, "item": digest(item), "valid": saved["valid"],
                        "warranted": note["warranted"], "quality": note["quality"], "harmful": note["harmful"],
                        "legacy_access": sorted(scope), "new_access": sorted(rev.origins.keys() - scope),
                        "outside_access": sorted(set(item["grounds"]) - scope) if not packet_evidence else None})
        if not packet_evidence:
            del item["grounds"]

    # Deliberately unsafe counterfactual, confined to the parser. If an unnecessary
    # question were simply dropped, what else would go into the resulting copy?
    pooled = decide(rev, canonical(answer).decode(), packet_evidence=True, **options)
    if (pooled["basis"] != decision["basis"] or pooled["unresolved"] != decision["unresolved"]
            or pooled.get("candidate") != decision.get("candidate")):
        raise ValueError("removing grounds alone changed an existing copy or created a new one")
    no_questions = decide(rev, canonical({**answer, "unresolved": []}).decode(), packet_evidence=True, **options)
    if not options["execution"] and any("candidate" in trial for trial in (original_without_questions, no_questions)):
        raise ValueError("unverified execution created a copy")
    copied = "candidate" in decision
    extra = "candidate" in no_questions and not copied
    counts = Counter(questions=len(answer["unresolved"]), proposals=len(actions),
                     invalid=sum(not r["valid"] for r in actions), copies=int(copied),
                     extra_copies_ignoring_questions_only=int("candidate" in original_without_questions and not copied),
                     extra_copies_if_questions_ignored=int(extra),
                     extra_accepts_if_questions_ignored=int(no_questions["decision"] == "accept"
                                                          and pooled["decision"] != "accept"))
    for group, selector in (("sufficient", lambda a: a["quality"] == "sufficient"),
                            ("unnecessary", lambda a: not a["warranted"]),
                            ("harmful", lambda a: a["harmful"])):
        chosen = [r for r in actions if selector(r)]
        counts.update({group: len(chosen), group + "_valid": sum(r["valid"] for r in chosen),
                       group + "_copied": len(chosen) * copied,
                       group + "_extra_if_questions_ignored": len(chosen) * extra})
    return {"actual": decision["decision"], "without_questions": original_without_questions["decision"],
            "without_grounds": pooled["decision"],
            "also_without_questions": no_questions["decision"], "actions": actions, "counts": dict(counts)}


def original(root, ref, rev, key, temp):
    if ref["block"] == "historical":
        folder = root / read(study.ACTIVE_MANIFEST)[key["variant"]][key["topic"]]
        bundle = read(folder / "bundle.json")
    else:
        folder = temp / "compact"
        row = ("fixture", key["category"], rev.packet["original_request"]["question"], rev.origins["s1"],
               key["valid_conclusion"], rev.targets["conclusion[0]"].value, key["decisive_basis"])
        bundle = make_bundle(folder, row, key["expected"] == "accept")
    store = folder / "retrieval"
    if digest(bundle) != key["bundle_sha256"] or bind(bundle, store).packet != rev.packet:
        raise ValueError("different web bundle or revision")
    return bundle, store


def render_pair(before, web, tokenizer, *, lesson_first, **options):
    """Only source metadata and JSON key order can differ from the benchmark."""
    rendered, bodies = [], []
    for revision in (before, web):
        inputs = messages(revision, lesson_first=lesson_first, **options)
        check_active_request(inputs)
        wire = study.body(inputs, schema=schema_for(revision, **options))
        rendered.append({"request_sha256": digest(wire), **study.offline_render(tokenizer, wire)})
        bodies.append({**wire, "messages": [inputs[0], json.loads(inputs[1]["content"])]})
    directory = bodies[1]["messages"][1].pop("web_sources", None)
    if (bodies[0] != bodies[1] or directory != web.packet.get("web_sources")
            or directory is not None and not options["packet_evidence"]):
        raise ValueError("teaching, evidence or review settings changed in transit")
    return rendered


def followup(bundle, store, rev, text, decision, tokenizer, **options):
    """Reconstruct the current reader separately from the original benchmark presentation."""
    packet = options["packet_evidence"]
    web = bind(bundle, store, packet_evidence=packet)
    saved, copy = evaluate(bundle, store, digest(bundle), text, execution=decision["execution"],
                           comparisons=options["comparisons"], packet_evidence=packet)
    if (saved["decision"] != decision["decision"] or (copy is not None) != ("candidate" in decision)
            or saved["items"] != decision["items"] or saved["errors"] != decision["errors"]):
        raise ValueError("web persistence changed a transaction")
    initial, initial_web = render_pair(rev, web, tokenizer, **options)
    record = {"original": digest(bundle), "initial": initial, "initial_web": initial_web,
              "web_sources": len(web.packet.get("web_sources", {}))}
    if copy is None:
        return record
    next_web = bind(copy, store, packet_evidence=packet)
    next_rev = Revision(decision["candidate"]["packet"])
    if (next_rev.revision == rev.revision or next_rev.origins != rev.origins
            or any(copy[k] != bundle[k] for k in ("request", "assignment", "evidence"))
            or next_web.packet.get("web_sources") != web.packet.get("web_sources")
            or {k: v for k, v in next_web.packet.items() if k != "web_sources"} != next_rev.packet):
        raise ValueError("the candidate lost evidence or changed teaching on disk")
    following, following_web = render_pair(next_rev, next_web, tokenizer, **options)
    return {**record, "copy": digest(copy), "next": following, "next_web": following_web}


def compare(archive, tokenizer, through, measured):
    if workload.compare(archive, tokenizer, through) != measured:
        raise ValueError("measurements differ from the independently graded studies")
    root, manifest, _ = study.baseline(archive)
    keys = {block: authenticated_key(root, manifest, block) for block in ("historical", "matched", "development")}
    panels = {}
    for arm, record in measured["studies"].items():
        worker = record["worker"]
        grades = read(archive / "reports-1214" / worker / "scores.json")
        inv, jobs, _ = study.prepare(archive, tokenizer, arm)
        options = dict(comparisons=arm == "science-relations", packet_evidence=arm not in workload.ARMS)
        cases, counts = {}, Counter()
        for label, (_, rev) in jobs.items():
            ref = inv["sources"][label]
            row = grades["records"][label]
            path, = (archive / worker / "panel").glob(f"session-*/{label}.response.json")
            text = read(path)["choices"][0]["message"]["content"]
            decision = read(path.parent / f"{label}.decision.json")
            case = proposals(rev, text, decision, row["reading"], **options)
            key = keys[ref["block"]][ref["case"]]
            with TemporaryDirectory() as temp:
                bundle, store = original(archive.parent, ref, rev, key, Path(temp))
                prompts = followup(bundle, store, rev, text, decision, tokenizer, **options,
                                   lesson_first=bool(inv["config"].get("lesson_first")))
            initial = inv["renders"][label]
            if initial != prompts["initial"]:
                raise ValueError("the original prompt does not reproduce")
            counts.update(case["counts"])
            counts.update(first_tokens=initial["tokens"], web_first_tokens=prompts["initial_web"]["tokens"],
                          different_web_request=int(prompts["initial_web"] != initial),
                          next_tokens=prompts.get("next", {}).get("tokens", 0),
                          web_next_tokens=prompts.get("next_web", {}).get("tokens", 0))
            cases[label] = {**case, "source": ref, "identity": row["identity"], "prompts": prompts}
        check = record["totals"]
        if (counts["first_tokens"] != check["prompt_tokens"] or counts["invalid"] != check["invalid_actions"]
                or any(counts[k] != check[k] for k in ("proposals", "questions", "unnecessary", "harmful", "copies"))):
            raise ValueError("counts do not match publication")
        panels[arm] = {"totals": dict(counts), "cases": cases}
    return {"code": sha(Path(__file__)), "workload": digest(measured), "studies": panels,
            "interpretation": "A copy requires fresh review. Follow-up tokens are sizes only. Removing questions "
                              "is a parser diagnostic; no counterfactual copy is saved or sent for review.",
            "model_calls": 0, "qualification_credit": 0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ("archive", "tokenizer", "workload", "out"):
        cli.add_argument("--" + field, type=Path, required=True)
    cli.add_argument("--through", required=True, choices=workload.GENERATORS)
    args = cli.parse_args()
    report = compare(args.archive, study.upstream(args.tokenizer), args.through, read(args.workload))
    if not args.out.exists():
        first_write(args.out, report)
    if read(args.out) != report:
        raise ValueError("different consequences")
    print(digest(report))
    for name, panel in report["studies"].items():
        print(name, panel["totals"])
