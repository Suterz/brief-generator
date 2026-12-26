"""Can the original citation contract express the edits actually proposed in packet review?

Analyst-supplied references, no new grades or saved candidates. Run from
the original citation checkout and a packet checkout with this directory
on PYTHONPATH. The two reports must agree, including all parser decisions.
"""
from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path

from briefgen.contracts import canonical, digest, read
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import decide
from briefgen.runtime import sha
from scripts import research_q8_integrated as study
from scripts.research_q8_diagnostic_ledger import first_write


CARVING, PRINTING = "d3-1-3", "d3-1-8"
EXCEPTION = "sometimes 2 colors were printed from a single block if the color areas were separated by a sufficient distance"
PACKET_RUN = "q8-1214-integrated-science-packet-648ca58"


def references(ref):
    """Identify the passages at issue. A reference here makes no assertion of entailment."""
    if ref["block"] == "historical" and ref["position"] in (10, 16):
        return {
            "facts/f1": [CARVING], "facts/f4": [PRINTING], "facts/f6": [PRINTING, CARVING],
            "scopes/f6": [PRINTING], "steps/0[1]": [CARVING], "steps/2[0]": [PRINTING],
            **{loc: [CARVING, PRINTING] for loc in (
                "steps/3[0]", "steps/3[1]", "conclusion[0]", "conclusion[2]", "visible_relationships/0[0]")},
        }, {("facts/f6", CARVING): EXCEPTION}
    if ref["block"] == "historical" and ref["position"] in (2, 21):
        return {"steps/2[0]": ["d1-2-6"], "steps/2[1]": ["d1-1-1", "d1-2-6"],
                "steps/3[2]": ["d1-1-1"], "transfer/question[0]": ["d1-1-1"],
                "transfer/answer[0]": ["d1-1-1"]}, {}
    if (ref["block"], ref["position"]) in study.PANELS["science"][2]:
        return {"conclusion[0]": ["s1"]}, {}
    raise ValueError("outside the science screen")


def restore(rev, answer, sources, quotes):
    """Compare a direct selection, a proper attachment, and an incorrect quote of the same source."""
    if digest(rev.packet) != rev.revision:
        raise ValueError("stale reviewed draft")
    selected, attached = deepcopy(answer), deepcopy(answer)
    for raw, naive, fixed in zip(answer["findings"], selected["findings"], attached["findings"], strict=True):
        loc = raw["location"]
        ids = sources.get(loc, [])
        if (set(raw) != {"location", "reason", "replacement"} or not ids or len(set(ids)) != len(ids)
                or set(ids) - rev.origins.keys() or loc not in rev.targets):
            raise ValueError("expected a text proposal and a reader-selected passage for this location")
        naive["grounds"] = ids
        available = rev.authorized(loc)
        fixed["grounds"] = [k for k in ids if k in available]
        if not fixed["grounds"]:
            raise ValueError("the comparison requires at least one existing ground per proposal")
        for key in ids:
            if key in available:
                continue
            text = quotes.get((loc, key), "")
            if not text or rev.origins[key].count(text) != 1:
                raise ValueError("expected a unique verbatim quotation")
            fixed.setdefault("add_evidence", []).append({"source": key, "quote": text})
    if attached == selected:
        return {"with_attachments": attached}
    changed = deepcopy(attached)
    for item in changed["findings"]:
        for addition in item.get("add_evidence", []):
            addition["quote"] += " This sentence is absent from the source."
    return {"all_in_grounds": selected, "with_attachments": attached, "changed_quote": changed}


def isolated(rev, answer, location, *, execution):
    """Try the same edit alone with each nonempty subset of its existing passage IDs."""
    item, = (it for it in answer["findings"] if it["location"] == location)
    available = sorted(rev.authorized(location) & rev.origins.keys())
    if len(available) not in (1, 2):
        raise ValueError("expected a science target with one or two passages")
    outcomes = []
    for size in range(1, len(available) + 1):
        for selected in combinations(available, size):
            proposal = {**item, "grounds": list(selected)}
            trial = {**answer, "findings": [proposal]}
            result = decide(rev, canonical(trial).decode(), execution=execution)
            row, = result["items"]
            if (row["submitted"] != proposal or result["unresolved"] != answer["unresolved"]
                    or result["basis"] != answer["basis"]):
                raise ValueError("single proposal changed during review")
            copy = result.get("candidate")
            if copy and (not execution or answer["unresolved"] or copy["authorization_changes"]
                         or copy["parent"] != rev.revision):
                raise ValueError("isolating an edit bypassed a block or changed access")
            outcomes.append({"grounds": proposal["grounds"], "valid": row["valid"], "decision": result["decision"],
                             "revision": copy["revision"] if copy else None, "digest": digest(result)})
    return outcomes


def replay(rev, final, saved, reading, tokenizer, sources, quotes):
    answer = json.loads(final)
    if (digest(final) != saved["final_sha256"] or digest(final) != reading["final_sha256"]
            or saved["revision"] != rev.revision or saved.get("evidence_policy") != "PacketEvidence/1"
            or saved["basis"] != answer["basis"] or saved["unresolved"] != answer["unresolved"]
            or [row["submitted"] for row in saved["items"]] != answer["findings"]):
        raise ValueError("different submission, reviewed draft or policy")
    harmful = []
    for item, note in zip(answer["findings"], reading["actions"], strict=True):
        if digest(item) != note["item_sha256"] or item["location"] != note["location"]:
            raise ValueError("changed assessment of the submitted action")
        if note["harmful"]:
            harmful.append(item["location"])
    variants = restore(rev, answer, sources, quotes)
    bound = variants["with_attachments"]
    additions = {item["location"]: item["add_evidence"] for item in bound["findings"] if "add_evidence" in item}
    outcomes = {}
    for name, trial in variants.items():
        result = decide(rev, canonical(trial).decode(), execution=saved["execution"])
        stripped = [{k: v for k, v in row["submitted"].items() if k not in ("grounds", "add_evidence")}
                    for row in result["items"]]
        if (result["basis"] != answer["basis"] or result["unresolved"] != answer["unresolved"]
                or stripped != answer["findings"]):
            raise ValueError("the parser altered the submitted teaching, reason or question")
        invalid = [r["submitted"]["location"] for r in result["items"] if not r["valid"]]
        if name != "with_attachments" and ("candidate" in result or set(invalid) != additions.keys()):
            raise ValueError("incorrect source selection or witness reached a copy")
        if "candidate" in result:
            before = saved.get("candidate")
            if not before:
                raise ValueError("restoring references made a previously unavailable copy")
            copy = result["candidate"]
            expected = deepcopy(before["packet"]["complete_brief"])
            for fact in expected["facts"]:
                fact["evidence_ids"].extend(a["source"] for a in additions.get("facts/" + fact["id"], []))
            after = Revision(copy["packet"])
            if (after.content != expected or after.origins != rev.origins or copy["lineage"] != before["lineage"]
                    or copy["parent"] != rev.revision):
                raise ValueError("changed teaching, evidence or target lineage")
        outcomes[name] = {"decision": result["decision"], "digest": digest(result), "invalid": invalid,
                          "harmful_valid": sorted(set(harmful) - set(invalid)),
                          "harmful_copied": harmful if "candidate" in result else [],
                          "authorization_changes": result.get("candidate", {}).get("authorization_changes")}

    def size(submission):
        return len(tokenizer.encode(canonical(submission).decode(), add_special_tokens=False).ids)

    return {"final": digest(final), "decision": digest(saved), "actual": saved["decision"],
            "questions": len(answer["unresolved"]), "harmful": harmful,
            "isolated": {loc: isolated(rev, answer, loc, execution=saved["execution"]) for loc in harmful},
            "bindings": [{k: v for k, v in item.items() if k in ("location", "grounds", "add_evidence")}
                         for item in bound["findings"]], "attachments": sum(map(len, additions.values())),
            "canonical_tokens_added": size(bound) - size(answer), "probes": outcomes}


def compare(archive, tokenizer, pin):
    """Use the original eight requests and the released, independently graded packet answers."""
    reports = archive / "reports-1214"
    measured = read(reports / "integrated-workload-v2.json")
    if (digest(measured) != pin or set(measured["studies"]) != {"science", "science-relations", "science-packet"}
            or measured["studies"]["science"]["worker"] != "q8-1214-integrated-science-82497d9"):
        raise ValueError("expected the pinned three-study comparison")
    study_row = measured["studies"]["science-packet"]
    scores = read(reports / PACKET_RUN / "scores.json")
    release = read(reports / PACKET_RUN / "workstation-release.json")
    if (study_row["worker"] != PACKET_RUN or digest(scores) != study_row["scores"]
            or digest(release) != study_row["release"] or release["complete_sha256"] != scores["complete_sha256"]):
        raise ValueError("missing independent grades or release record")
    original, jobs, _ = study.prepare(archive, tokenizer, "science")
    totals, cases = Counter(), {}
    for label, (wire, rev) in jobs.items():
        ref = original["sources"][label]
        row = scores["records"][label]
        earlier = measured["studies"]["science"]["cases"][label]
        path, = (archive / PACKET_RUN / "panel").glob(f"session-*/{label}.response.json")
        final = read(path)["choices"][0]["message"].get("content") or ""
        saved = read(path.parent / f"{label}.decision.json")
        identity = digest({"source": ref, "response_sha256": sha(path), "final_sha256": digest(final),
                           "decision_sha256": digest(saved)})
        prior, = (archive / measured["studies"]["science"]["worker"] / "panel").glob(
            f"session-*/{label}.request-wire.json")
        if (ref != earlier["source"] or ref != row["source"] or wire != read(prior) or row["identity"] != identity
                or saved["execution"] != row["execution"] or saved["decision"] != row["actual"]
                or row["identity"] != study_row["cases"][label]["identity"]):
            raise ValueError("different lesson, original request or assessed answer")
        result = replay(rev, final, saved, row["reading"], tokenizer, *references(ref))
        cases[label] = {"source": ref, "identity": row["identity"], "bound_request": digest(wire), **result}
        probe = result["probes"]["with_attachments"]
        attempts = [a for group in result["isolated"].values() for a in group]
        totals.update(proposals=len(result["bindings"]), grounds=sum(len(r["grounds"]) for r in result["bindings"]),
                      attachments=result["attachments"], questions=result["questions"],
                      invalid=len(probe["invalid"]), harmful=len(result["harmful"]),
                      harmful_valid=len(probe["harmful_valid"]), harmful_copied=len(probe["harmful_copied"]),
                      isolated_variants=len(attempts), isolated_copies=sum(a["revision"] is not None for a in attempts),
                      copies=int(probe["authorization_changes"] is not None),
                      canonical_tokens_added=result["canonical_tokens_added"])
    if any(totals[k] != study_row["totals"][k] for k in ("proposals", "harmful", "questions")):
        raise ValueError("different proposal census")
    return {"workload": pin, "code": sha(Path(__file__)), "cases": cases, "totals": dict(totals),
            "model_calls": 0, "qualification_credit": 0,
            "interpretation": "Reader-assigned references only. Passage eligibility cannot establish entailment. "
                              "No prediction of model behavior, cost or fresh acceptance."}


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for field in ("archive", "tokenizer", "out"):
        cli.add_argument("--" + field, type=Path, required=True)
    cli.add_argument("--pin", required=True, help="canonical digest of integrated-workload-v2.json")
    args = cli.parse_args()
    record = compare(args.archive, study.upstream(args.tokenizer), args.pin)
    if not args.out.exists():
        first_write(args.out, record)
    if record != read(args.out):
        raise ValueError("the two legacy replays disagree")
    print(digest(record), record["totals"])
    for label, row in record["cases"].items():
        print(label, row["actual"], {k: (v["decision"], v["invalid"]) for k, v in row["probes"].items()})
