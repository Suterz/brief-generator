"""Offline exercise of PacketEvidence/1. Only the HTTP responses are scripted.

Use isolated jobs made from the unsealed, source-bound inputs. Reader-supplied
actions here test the interface and make no claim about reviewer performance.
"""
from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis.integrated_controls import TOPICS, adjustments, verify_adjustments
from analysis.integrated_revisions import authenticated_key, historical_edits
from analysis.integrated_transport import fixture_input, transport
from briefgen.contracts import digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST
from briefgen.repair_budget import ENVIRONMENT_KEY, verify_budget
from briefgen.review_bundle import bind, read_packet_trial
from briefgen.reviewer_integrated import PACKET, messages, schema_for
from briefgen.runtime import sha
from scripts import research_integrated_workflow as workflow
from scripts import research_q8_integrated as study
from scripts.research_benchmark import make_bundle
from scripts.research_q8_diagnostic_ledger import first_write


def classroom_actions(position, before, key, samples):
    """Use the teaching text of the matched sound counterpart where it applies."""
    fixes = {3: 9, 5: 17, 6: 7, 12: 4, 13: 10, 14: 7, 18: 10, 26: 9}
    actions = []
    for loc in key["material"]:
        item = {"location": loc, "reason": key["basis"]}
        if position in (2, 25):
            item["replacement"] = before.targets[loc].value.replace("12 mm", "21 mm")
        elif position == 8:
            item["replacement"] = samples[16].content["steps"][1]["explanation"]
        elif position == 21:
            item["replacement"] = ("The light comes on if the parcel weighs at least 13 kg and stays off "
                                   "for a lighter parcel.")
        elif position == 22:
            item["replacement"] = "Pushing the left end down raises the right end and lifts the pin."
        else:
            value = samples[fixes[position]].targets[loc].value
            if loc.startswith("derivations/"):
                item["calculation"] = {k: v for k, v in value.items() if k != "id"}
            else:
                item["replacement"] = value
        actions.append(item)
    questions = ["What depth does a legible signed card give for the north plot at 08:00?"] if position == 24 else []
    if bool(questions) != (key["expected"] == "withhold"):
        raise ValueError("unexpected classroom disposition")
    return actions, questions


def fixtures(archive, source, tmp):
    root, manifest, _ = study.baseline(archive)
    active = read(ACTIVE_MANIFEST)
    keys = {block: authenticated_key(root, manifest, block) for block in ("historical", "matched", "development")}
    for ref, before in study.originals(root, manifest, [("historical", n) for n in range(1, 34)]):
        pos = ref["position"]
        key = keys["historical"][ref["case"]]
        path = source / active[key["variant"]][key["topic"]]
        edits = adjustments(pos, before) if pos in TOPICS else historical_edits(pos, before)
        actions = [{k: item[k] for k in ("location", "reason", "replacement")}
                   for item in edits if "replacement" in item]
        yield ref, before, path, key, actions, []
    bank = root.parent / "integrated-transfer-v1"
    keys["transfer"] = read(bank / "grading-key.json")
    samples = list(study.authored(root, study.PANELS["transfer"][2]))
    if read(bank / "manifest.json")["keys"] != digest(keys["transfer"]):
        raise ValueError("changed classroom key")
    controls = {ref["position"]: rev for ref, rev in samples}
    for ref, before in samples:
        key = keys["transfer"][ref["case"]]
        actions, questions = classroom_actions(ref["position"], before, key, controls)
        yield ref, before, bank / "bundles" / ref["case"], key, actions, questions
    # These three compact pairs have identical prose within each pair. Both
    # library requests explicitly ask which record supports Sunday closure.
    for ref, before in study.originals(root, manifest, study.PANELS["citations"][2]):
        if ref["block"] == "matched" and ref["position"] in (1, 2):
            continue  # The two original doorway briefs already occur in the 33.
        key = keys[ref["block"]][ref["case"]]
        path = tmp / (ref["block"] + str(ref["position"]))
        value = before.origins["s2"]
        make_bundle(path, ("fixture", "citation", before.packet["original_request"]["question"],
                           before.origins["s1"], value, value, key["decisive_basis"]), key["expected"] == "accept")
        actions = []
        if ref["block"] == "development":
            actions.append({"location": "conclusion[0]", "reason": "The question asks for the reference.",
                            "replacement": "The second record (s2) says the library is closed on Sundays."})
        yield ref, before, path, key, actions, []


def verify_copy(before, after, actions):
    if not actions:
        if after.packet != before.packet:
            raise ValueError("unchanged lesson was rewritten")
    elif any("calculation" in item for item in actions):
        # Only the lamp calculation changes. Check including every dependency.
        expected = deepcopy(before.packet)
        expected["complete_brief"]["derivations"][0].update(expression="30 * 3", result="90")
        expected["checked_calculations"]["calc-a"] = "30 * 3; recomputed result: 90"
        if after.packet != expected:
            raise ValueError("the lamp schedule, meaning or arithmetic changed")
    elif verify_adjustments(before, after, actions):
        raise ValueError("unexpected source changes")


def exercise(path, key, before, actions, questions, tmp, profile, tokenizer, prior, *, lesson_first=False):
    original = read(path / "bundle.json")
    if digest(original) != key["bundle_sha256"]:
        raise ValueError("different input bundle")
    saved, snapshots = fixture_input(tmp, original, path / "retrieval", before.revision)
    out = tmp / "trial"
    send = transport(tmp, profile, tokenizer, actions, False, unresolved=questions)
    invoke = workflow.q8_reviewer(tokenizer, send, seed=437, prior_ids=prior)
    report = workflow.trial(saved, snapshots, out, invoke, packet_evidence=True, lesson_first=lesson_first)
    verify_budget(report["repair_budget"], report)
    if (report["status"] != ("withhold" if questions else "accept") or report["qualification_credit"]
            or report["release"] or report["lesson_first"] is not lesson_first
            or len(report["history"]) != 1 + bool(actions)
            or len(report["repair_history"]) != int(bool(actions))):
        raise ValueError("incorrect transaction or resource use")
    docs = {r["id"]: {k: r[k] for k in ("publisher", "url", "retrieved_at")}
            for r in original["evidence"]["sources"] if not r["url"].startswith("urn:")}
    attempts = []
    for n, row in enumerate(report["history"], 1):
        step = out / f"review-{n:02}"
        rev = bind(read(step / "bundle.json"), snapshots, packet_evidence=True)
        expected = study.body(messages(rev, packet_evidence=True, lesson_first=lesson_first),
                              schema=schema_for(rev, packet_evidence=True))
        data = json.loads(expected["messages"][1]["content"])
        if data.get("web_sources", {}) != docs or rev.packet.get("web_sources", {}) != docs:
            raise ValueError("missing source metadata in the review")
        result = read(step / "return.json")
        audit = result["receipt"]["audit"]
        decision = read(step / "decision.json")
        if (not result["execution"] or audit["request_sha256"] != digest(expected)
                or row["return_sha256"] != digest(result) or row["review"] != digest(decision)
                or audit["token_ids_sha256"] != audit["upstream_ids_sha256"]
                or [r["submitted"] for r in decision["items"]] != (actions if n == 1 else [])
                or decision["unresolved"] != questions or decision["evidence_policy"] != PACKET):
            raise ValueError("changed review or proposal")
        attempts.append({"revision": rev.revision, "request": digest(expected), "decision": digest(decision),
                         "tokens": result["receipt"]["prompt_tokens"], "ticket": row.get("ticket")})
    record = {"parent": digest(original), "attempts": attempts, "actions": len(actions),
              "status": report["status"], "tickets": len(report["repair_history"])}
    if questions:
        if (out / "bundle.json").exists() or (out / "explanation.md").exists():
            raise ValueError("released an unresolved reading")
        return record
    document = read(out / "bundle.json")
    accepted, settings = read_packet_trial(document, out)
    after = bind(accepted, snapshots)
    verify_copy(before, after, actions)
    text = (out / "explanation.md").read_text()
    if any(f"[{d['publisher']}]({d['url']}) (retrieved {d['retrieved_at']})" not in text for d in docs.values()):
        raise ValueError("missing acquisition details")
    if (settings != report["repair_budget"] or accepted["evidence"] != original["evidence"]
            or accepted["brief"]["revision"] != original["brief"]["revision"] + bool(actions)
            or any(tag in text for tag in ("Evidence: ", "Origin: ", "## Additional citations"))
            or any(f"`{key}`:" not in text or " ".join(quote.split()) not in text
                   for key, quote in after.origins.items())):
        raise ValueError("wrong support, display or budget")
    return {**record, "accepted": digest(accepted), "key": sha(out / "explanation.md"),
            "passages": len(accepted["evidence"]["passages"]), "origins": digest(after.origins),
            "calculations": len(after.content["derivations"]), "teaching": digest(after.content)}


def check(archive, source, tokenizer, *, lesson_first=False):
    if ENVIRONMENT_KEY in os.environ:
        raise ValueError("disposable jobs only")
    _, _, prior = study.baseline(archive)
    profile = archive / "q8-1214-diagnostic-220b44f/panel/premises-1437"
    rows = {}
    with TemporaryDirectory() as bank:
        for ref, before, path, key, actions, questions in fixtures(archive, source, Path(bank)):
            with TemporaryDirectory() as job:
                name = f'{ref["block"]}/{ref["position"]}'
                rows[name] = exercise(path, key, before, actions, questions, Path(job), profile, tokenizer, prior,
                                      lesson_first=lesson_first)
    for block, i, j in (("matched", 3, 10), ("matched", 16, 18), ("development", 3, 20),
                        ("transfer", 4, 15), ("transfer", 4, 23), ("transfer", 2, 25)):
        a, b = (rows[f"{block}/{pos}"] for pos in (i, j))
        if a["key"] != b["key"] or a["attempts"][0]["request"] == b["attempts"][0]["request"]:
            raise ValueError("a draft hint affected the displayed answer or disappeared from review")
    if len(rows) != 65 or rows["transfer/4"]["key"] == rows["transfer/25"]["key"]:
        raise ValueError("incomplete comparison or ineffective measurement change")
    return {"policy": PACKET, "lesson_first": lesson_first, "http": "simulated",
            "qualification_credit": 0, "model_calls": 0,
            "code": sha(Path(__file__)), "workflow": sha(Path(workflow.__file__)), "cases": rows}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("archive", "source", "tokenizer", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--lesson-first", action="store_true")
    args = parser.parse_args()
    result = check(args.archive, args.source, study.upstream(args.tokenizer), lesson_first=args.lesson_first)
    if not args.out.exists():
        first_write(args.out, result)
    if read(args.out) != result:
        raise ValueError("offline packet transport changed")
    cases = result["cases"].values()
    print(digest(result), len(cases), Counter(row["status"] for row in cases))
    print({key: sum(row.get(key, 0) for row in cases)
           for key in ("actions", "tickets", "passages", "calculations")})
    print("requests", sum(len(row["attempts"]) for row in cases),
          "tokens", sum(entry["tokens"] for row in cases for entry in row["attempts"]))
