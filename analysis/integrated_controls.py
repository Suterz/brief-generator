"""Prospective historical controls. Keep v3 inputs, readings and grades immutable.

Build only from authenticated unsealed snapshots. The nine original disagreements
remain separate challenges. A control is a teaching reference, never an example
of how a model answered or a reason to credit a previous run.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path

from analysis.integrated_revisions import authenticated_key, citation, fixture_answer, historical_edits, text
from briefgen.contracts import digest, read
from briefgen.educational_quality import ACTIVE_MANIFEST, ACTIVE_SHA
from briefgen.review_bundle import bind, evaluate
from briefgen.review_revision import get, inventory
from briefgen.runtime import sha
from scripts.research_benchmark_scope import check_active_key, check_active_packet
from scripts.research_q8_diagnostic_inventory import index_files
from scripts.research_q8_diagnostic_ledger import first_write
from scripts.research_q8_integrated import BASE, baseline, originals


TOPICS = {4: "15", 7: "09", 9: "13", 19: "14", 20: "04", 22: "24", 25: "03", 26: "10", 32: "17"}
VERSION = "IntegratedControls/1"


def adjustments(pos, before):
    if pos not in TOPICS:
        raise ValueError("no adjudication for this position")
    if pos == 7:
        # The calculator also supplies the nesting relationship. Neither
        # excerpt gives the exact line along which the stitch passes.
        definition = citation("terms/0", "d2-1-1", "folding sheets of paper in half and nesting them",
                              "The original binding says each joined sheet gives four pages. "
                              "The calculator explains how the sheets nest.")
        definition.update(replacement="A booklet made here by nesting and joining sheets folded in half. "
                                      "Each folded sheet contributes four pages.")
        return [*historical_edits(pos, before), definition]
    if pos == 9:
        intro = citation("introduction[0]", "d2-5-1", "confirmed using visual matches between the two graphs",
                         "The oak-board source supplies the visual check. The general definition of crossdating "
                         "also allows other suitable references.")
        intro.update(replacement="To date rings in old timber, researchers can compare the pattern with a suitable "
                                 "dated regional record, using statistical and visual checks as in the oak example.")
        return [intro, text("conclusion[2]", "d2-5-1",
                            "The timber's rings must overlap the reference interval. In the oak-board procedure, "
                            "replication across independent chronologies and visual confirmation are essential. "
                            "Researchers prefer to include both local and regional chronologies.",
                            "The particular mix of reference chronologies is preferred. The source separately "
                            "requires replication and visual confirmation.")]
    if pos == 20:
        return [text("steps/3[0]", "d1-5-1",
                     "A change that disappears on drying was temporary. Further wet agitation can itself cause "
                     "felting, so matting afterward alone cannot establish that the garment was already felted. "
                     "In a controlled test, "
                     "researchers compare dimensions, mass per area, thickness and surface after each stage of wet agitation.",
                     "Preserve the controlled comparison without recommending a potentially irreversible test "
                     "to determine the garment's prior state.")]
    if pos == 22:
        # d3-2-1 carries an explicit warning about its reliability. The
        # American English record supports a real merger with contrasting speakers.
        definition = "words that mean different things but have the same pronunciation (regardless of spelling)"
        items = [citation(loc, "d2-1-1", definition, "The locally cited homograph examples do not establish "
                          "that homophones may have different spellings.") for loc in ("facts/f4", "terms/0")]
        items.extend([
            text("steps/3[2]", "d5-3-2",
                 "Specify the accent when you compare pronunciation: two vowels that are distinct for one "
                 "speaker can merge for another.",
                 "The American English evidence establishes a merger without relying on the disputed appendix."),
            text("conclusion[3]", "d5-3-2",
                 "A vowel merger can make two words sound alike for some speakers while others keep them distinct.",
                 "A supported merger illustrates the contrast without an extra claim about splits."),
        ])
        for loc in ("facts/f8", "steps/3[3]", "conclusion[4]"):
            items.append(text(loc, "d5-3-2",
                              "In American English, speakers with the cot–caught merger pronounce the words alike. "
                              "Standard descriptions of the unmerged contrast use [ɑ] for cot and [ɔ] for caught.",
                              "The specific symbols describe the American English contrast in the source."))
        return items
    if pos == 25:
        reason = "A walker can change viewpoint. The relevant reference is the bend itself."
        return [
            text("terms/0", "d1-1-1", "The bank on the outside of the bend. In the NPS example water moves "
                 "faster along this edge and erodes the bank.", reason),
            text("terms/1", "d1-1-1", "The bank on the inside of the bend. In the NPS example slower flow "
                 "along this edge allows sediment to accumulate.", reason),
        ]
    return historical_edits(pos, before)


def verify_adjustments(before, after, actions):
    """Verify the exact text and dependencies independently of revision.apply and its lineage."""
    expected = deepcopy(before.content)
    added, wanted, changes = {}, {}, {}
    for action in actions:
        loc = action["location"]
        target = before.targets[loc]
        if loc in wanted:
            raise ValueError("duplicate control action")
        wanted[loc] = action.get("replacement", target.value)
        if "replacement" in action:
            path = target.path
            changes.setdefault(path, []).append((target.start, target.end, wanted[loc]))
        if action.get("add_evidence"):
            ids = [r["source"] for r in action["add_evidence"]]
            added[loc] = ids
            if loc.startswith("facts/"):
                get(expected, target.path[:-1])["evidence_ids"].extend(ids)
                added["scopes/" + loc.split("/")[1]] = ids
    for path, group in changes.items():
        raw = get(before.content, path)
        start, parts = 0, []
        for left, right, content in sorted(group):
            parts.extend([raw[start:left], content])
            start = len(raw) if right is None else right
        get(expected, path[:-1])[path[-1]] = "".join([*parts, raw[start:]])
    immutable = ("original_request", "assignment", "material_roles", "checked_calculations",
                 "retained_excerpts", "evidence_rule")
    if (expected != after.content or any(before.packet[k] != after.packet[k] for k in immutable)
            or before.revision == after.revision):
        raise ValueError("control changed content outside the adjudication")
    native = inventory(expected, before.origins, {})[1]
    by_path = {}
    for loc, target in after.targets.items():
        by_path.setdefault(target.path, []).append(loc)
    # Align in textual order. Every new sentence must have the original
    # evidence plus the stated change.
    expected_local = {}
    for loc, target in before.targets.items():
        names, value = by_path[target.path], wanted.get(loc, target.value)
        seen = ""
        while names:
            name = names.pop(0)
            next_value = after.targets[name].value
            seen = " ".join([seen, next_value]).strip() if isinstance(next_value, str) else next_value
            expected_refs = before.authorized(loc) | set(added.get(loc, ()))
            if after.authorized(name) != expected_refs:
                raise ValueError(f"{loc}: unapproved evidence delta")
            missing = expected_refs - set().union(*native[name].values())
            if missing:
                expected_local[name] = sorted(missing)
            if seen == value:
                break
        if seen != value:
            raise ValueError(f"{loc}: unmatched control text")
    if any(by_path.values()) or {k: v["sources"] for k, v in after.local.items()} != expected_local:
        raise ValueError("unexpected local or unaccounted assertion")
    return added


def construct(archive, source):
    root, manifest, _ = baseline(archive)
    inventory = read(ACTIVE_MANIFEST)
    key = authenticated_key(root, manifest, "historical")
    updated, packets, changed, records = deepcopy(key), {}, {}, {}
    parents, indices = [], []
    for ref, before in originals(root, manifest, [("historical", n) for n in range(1, 34)]):
        pos, name = ref["position"], ref["case"]
        old = key[name]
        folder = source / inventory[old["variant"]][old["topic"]]
        bundle = read(folder / "bundle.json")
        store = folder / "retrieval"
        if digest(bundle) != old["bundle_sha256"] or bind(bundle, store).packet != before.packet:
            raise ValueError(f"{pos}: unverified history")
        parents.append(before.revision)
        indices.append(name)
        packets[name] = before.packet
        if pos not in TOPICS:
            continue
        if old["expected"] != "accept" or old["variant"] != "accepted" or old["topic"] != TOPICS[pos]:
            raise ValueError("only the named positive controls may change")
        actions = adjustments(pos, before)
        result, copy = evaluate(bundle, store, old["bundle_sha256"], fixture_answer(actions), execution=True)
        if not copy or result["errors"] or digest(bundle) != old["bundle_sha256"]:
            raise ValueError(f"{pos}: control could not be constructed: {result['errors']}")
        after = bind(copy, store)
        additions = verify_adjustments(before, after, actions)
        if (copy["brief"]["revision"] != bundle["brief"]["revision"] + 1 or
                any(copy[k] != bundle[k] for k in ("assignment", "request", "evidence", "workflow"))):
            raise ValueError("changed control inputs")
        packets[name], changed[name] = after.packet, copy
        updated[name]["bundle_sha256"] = digest(copy)
        records[name] = {"position": pos, "original_key": old, "parent": before.revision,
                         "revision": after.revision, "actions": actions,
                         "added": additions, "before_targets": len(before.targets),
                         "after_targets": len(after.targets), "copy_sha256": digest(copy)}
    check_active_packet(packets)
    check_active_key(updated)
    if (len(records) != len(TOPICS) or len(set(parents) | {digest(p) for p in packets.values()}) != 33 + len(TOPICS)
            or any(updated[n]["expected"] != k["expected"] for n, k in key.items())):
        raise ValueError("unexpected control coverage")
    return {"packets.json": packets, "grading-key.json": updated, "changes.json": records,
            "order.json": indices, **{f"copies/{label}.json": b for label, b in changed.items()}}


def publish(folder, data, *, verify):
    if not verify:
        folder.mkdir(mode=0o700)
        (folder / "copies").mkdir()
    for name, value in data.items():
        if not verify:
            first_write(folder / name, value)
        if read(folder / name) != value:
            raise ValueError(f"{name}: control history changed")
    files = index_files(folder)
    files.pop("manifest.json", None)
    if files.keys() != data.keys():
        raise ValueError("control inventory changed")
    result = {"protocol": VERSION, "historical": ACTIVE_SHA, "diagnostic": BASE,
              "sealed": False, "model_calls": 0, "qualification_credit": 0,
              "files": files, "cases": len(data["packets.json"]), "adjusted": len(data["changes.json"]),
              "balance": dict(Counter(k["expected"] for k in data["grading-key.json"].values())),
              "author": sha(Path(__file__))}
    if not verify:
        first_write(folder / "manifest.json", result)
    if read(folder / "manifest.json") != result:
        raise ValueError("control manifest changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = construct(args.archive, args.source)
    report = publish(args.out, data, verify=args.verify)
    print(digest(report), report["cases"], report["adjusted"], report["balance"])


if __name__ == "__main__":
    main()
