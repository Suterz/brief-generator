"""Offline source-bound revision tests. These are reader-supplied fixtures, never model results."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from analysis.integrated_assessment import exact_copy, obligations
from briefgen.contracts import canonical, digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST
from briefgen.review_bundle import bind, evaluate
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import decide, messages
from briefgen.runtime import sha
from scripts.research_benchmark_scope import check_active_key
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_integrated import BASE, baseline, originals


def citation(loc, source, quote, reason):
    return {"location": loc, "grounds": [], "reason": reason, "add_evidence": [{"source": source, "quote": quote}]}


def text(loc, source, replacement, reason):
    return {"location": loc, "grounds": [source], "reason": reason, "replacement": replacement}


def historical_edits(position, rev):
    """Position in the authenticated historical bank; protect the original v3 keys."""
    if position == 4:
        return [citation("steps/1[1]", "d2-1-2", "bill initially.",
                         "The clause identifying the committees continues across the passage boundary.")]
    if position == 7:
        return [citation(loc, "d2-1-1", "called plus cover, add four more pages and one more sheet.",
                         "The example uses the printer's separate cover rule in addition to its interior calculation.")
                for loc in ("example/assumptions[1]", "example/result[1]", "example/limits[0]", "example/limits[1]")]
    if position == 8:
        result = []
        for loc in ("facts/f4", "steps/2[0]", "conclusion[2]"):
            value = rev.targets[loc].value.replace("Blindfolded seals", "One blindfolded seal").replace(
                "blindfolded seals", "one blindfolded seal")
            result.append(text(loc, "d1-2-12", value, "The later series involved a single test animal."))
        return result
    if position == 9:
        return [
            citation("introduction[0]", "d2-5-1", "confirmed using visual matches between the two graphs",
                     "The procedure's visual confirmation is supplied in the retained oak-board account."),
            text("conclusion[2]", "d2-5-1",
                 "The rings must overlap the reference interval. The oak-board procedure requires replication "
                 "and visual confirmation and favors including both local and regional chronologies.",
                 "A preference for a particular mix of references became a requirement."),
        ]
    if position == 10:
        return [text("conclusion[0]", "d3-1-8",
                     "In a traditional Japanese multiblock print, the keyblock supplies the outlines and "
                     "the color blocks supply the colors in successive impressions on the same sheet.",
                     "Block functions and registration leave their relative printing order open.")]
    if position == 19:
        return [citation("introduction[2]", "d2-1-2",
                         "the same as that in the upstream portion of the canal, the upper gates are opened",
                         "The continuation supplies the operating condition for opening the upper gates.")]
    if position == 20:
        return [text("steps/3[0]", "d1-5-1",
                     "A change that disappears as the garment dries was temporary. Further wet agitation "
                     "can itself cause felting. To compare felting and relaxation under controlled conditions, "
                     "measure dimensions, mass per area, thickness and surface after each stage of wet agitation.",
                     "A fresh exposure can cause the change we are trying to diagnose.")]
    if position == 21:
        return [
            text("steps/2[0]", "d1-2-6",
                 "Bending stress at a point depends on the bending moment M, its distance y from the neutral "
                 "axis and the second moment of area I: its magnitude is |My/I|.",
                 "The location factor is present in the source."),
            text("steps/2[1]", "d1-2-6",
                 "Folding changes both y and I, so even for the same bending moment, increasing I alone cannot "
                 "tell us that stress decreases. The larger I helps the sheet resist bending across the gap.",
                 "The supported stiffness comparison does not settle stress at a point that has moved."),
        ]
    if position == 22:
        definition = "words that mean different things but have the same pronunciation (regardless of spelling)"
        split = ("phonemic splits and mergers. Where the split or merger is not complete throughout the "
                 "language this can lead to a situation where a pair of words are homophones in one dialect "
                 "but not so in another.")
        items = [citation(loc, "d2-1-1", definition, "The definition allows different spellings.")
                 for loc in ("facts/f4", "terms/0")]
        items.extend(citation(loc, "d3-2-1", split, "The general split and merger account needs its own support.")
                     for loc in ("steps/3[2]", "conclusion[3]"))
        for loc in ("facts/f8", "steps/3[3]", "conclusion[4]"):
            items.append(text(loc, "d5-3-2",
                              "In American English, speakers with the cot–caught merger pronounce the pair "
                              "alike. Standard descriptions of the unmerged contrast use [ɑ] for cot and [ɔ] "
                              "for caught.", "The source limits these transcriptions to American English."))
        return items
    if position == 26:
        return [citation("visible_relationships/1[1]", "d1-4-1",
                         "approximately 30 times that released by an earthquake of M 6; an earthquake of M 8 "
                         "releases 900 times (30x30) the energy of an earthquake of M 6.",
                         "The supplied moment-magnitude calculation does not give these Richter figures.")]
    if position == 27:
        return [citation(loc, "d5-4-58", "retain their true size, shape, and proportions.",
                         "The continuation supplies the true-size relationship for parallel surfaces.")
                for loc in ("facts/f4", "steps/1[1]", "terms/2")]
    if position == 32:
        return [text(loc, "d2-2-3", rev.targets[loc].value.replace(
            "often over 100,000 entries", "which can contain over 100,000 entries"),
            "The source states a possible dictionary size without estimating prevalence.")
            for loc in ("facts/f5", "conclusion[0]")]
    return []


def authenticated_key(root, manifest, block):
    keys = read(root / block / "grading-key.json")
    check_active_key(keys)
    if digest(keys) != manifest["blocks"][block]["config"]["key_sha256"]:
        raise ValueError("inconsistent key")
    return keys


def fixture_answer(items):
    return canonical({"basis": "Offline application fixture; no semantic verdict.",
                      "findings": items, "unresolved": []}).decode()


def check_historical(source, root, manifest):
    cases = read(ACTIVE_MANIFEST)
    key = authenticated_key(root, manifest, "historical")
    results = {}
    positions = [("historical", n) for n in range(1, 34)]
    for ref, rev in originals(root, manifest, positions):
        pos, name = ref["position"], ref["case"]
        expected = key[name]
        path = source / cases[expected["variant"]][expected["topic"]]
        store = path / "retrieval"
        original = read(path / "bundle.json")
        before = bind(original, store)
        if (before.revision != rev.revision or messages(before) != messages(rev)
                or digest(original) != expected["bundle_sha256"]):
            raise ValueError(f"{pos}: input diverges from the frozen source")
        result = results[name] = {**ref, "bundle": digest(original), "revision": before.revision,
                                  "targets": len(before.targets), "v3_label": expected["expected"]}
        items = historical_edits(pos, rev)
        if not items:
            continue
        report, copy = evaluate(original, store, digest(original), fixture_answer(items), execution=True)
        if not copy or report["errors"] or digest(original) != expected["bundle_sha256"]:
            raise ValueError(f"{pos}: revision failure {report['errors']}")
        after = bind(json.loads(canonical(copy)), store)
        candidate = report["candidate"]
        if (after.revision != candidate["revision"] or digest(copy) != report["candidate_sha256"]
                or copy["brief"]["revision"] != original["brief"]["revision"] + 1
                or any(copy[k] != original[k] for k in ("request", "assignment", "evidence", "workflow"))):
            raise ValueError(f"{pos}: serialization lost content or evidence")
        if expected["expected"] != "accept" and (not exact_copy(rev, report, expected)
                or set(obligations(expected)) != {i["location"] for i in items}):
            raise ValueError(f"{pos}: unexpected correction delta")
        added = {i["location"]: [r["source"] for r in i["add_evidence"]] for i in items if i.get("add_evidence")}
        if pos == 27:
            added.update({loc: ["d5-4-58"] for loc in ("steps/1[0]", "visible_relationships/0[0]", "scopes/f4")})
        elif pos == 22:
            added["scopes/f4"] = ["d2-1-1"]
        if candidate["authorization_changes"] != {loc: {"added": refs, "removed": []} for loc, refs in added.items()}:
            raise ValueError(f"{pos}: unexpected authorization change {candidate['authorization_changes']}")
        if report["decision"] == "citation_repair" and rev.targets != after.targets:
            raise ValueError(f"{pos}: citation repair affected teaching content")
        if pos in (4, 7, 19, 26):
            damaged = deepcopy(copy)
            damaged["claim_citations"]["records"][items[0]["location"]]["target_sha256"] = "stale"
            try:
                bind(damaged, store)
            except ValueError as error:
                if "stale" not in str(error):
                    raise
            else:
                raise ValueError("accepted stale support")
        result.update(fixture=items, candidate_sha256=digest(copy), changed=after.revision,
                      authorization_changes=candidate["authorization_changes"],
                      local_citations=after.local, schema=copy["schema_version"])
    return results


def compact_citations(root, manifest):
    results = {}
    for ref, rev in originals(root, manifest, [("matched", 3), ("matched", 18), ("development", 20)]):
        key = authenticated_key(root, manifest, ref["block"])[ref["case"]]
        items = [citation(loc, "s2", rev.origins["s2"], "The second source supplies the record.")
                 for loc in ("facts/f2", "conclusion[0]")]
        result = decide(rev, fixture_answer(items), execution=True)
        if result["decision"] != "citation_repair" or not exact_copy(rev, result, key):
            raise ValueError("unexpected compact citation revision")
        results[ref["case"]] = {**ref, "fixture": items, "receipt": digest(result)}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    root, manifest, _ = baseline(args.archive)
    history = check_historical(args.source, root, manifest)
    compact = compact_citations(root, manifest)
    receipt = {"inventory": BASE, "fixture_code": sha(Path(__file__)), "qualification_credit": 0,
               "model_calls": 0, "historical": history, "compact": compact}
    if args.out:
        if args.out.exists():
            if read(args.out) != receipt:
                raise ValueError("changed fixture results")
        else:
            first_write(args.out, receipt)
    print(digest(receipt), {"bound_originals": len(history), "targets": sum(r["targets"] for r in history.values()),
                            "historical_copies": sum("fixture" in r for r in history.values()),
                            "compact_copies": len(compact)})


if __name__ == "__main__":
    main()
