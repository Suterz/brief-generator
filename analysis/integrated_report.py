"""Trace an independently graded review from the submitted actions to the actual copy."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import integrated_assessment as grading
else:
    # From a generating checkout, use this directory on PYTHONPATH to
    # keep both offline modules together even if it has an older analysis/.
    import integrated_assessment as grading
from briefgen.contracts import digest, read
from briefgen.review_revision import Revision
from briefgen.runtime import sha
from scripts.research_q8_audit import upstream
from scripts.research_q8_diagnostic_ledger import first_write


def changes(before, candidate):
    """Attribute changes to the original assertion even if the number of sentences changes."""
    if not candidate:
        return {}, None
    after = Revision(candidate["packet"])
    lineage = candidate["lineage"]
    names = [name for group in lineage.values() for name in group]
    if (lineage.keys() != before.targets.keys() or not all(lineage.values())
            or len(names) != len(set(names)) or set(names) != after.targets.keys()):
        raise ValueError("missing or overlapping assertions")
    delta = {}
    for loc, group in lineage.items():
        for name in group:
            old, new = before.authorized(loc), after.authorized(name)
            if old != new:
                delta[name] = {"added": sorted(new - old), "removed": sorted(old - new)}
    if delta != candidate["authorization_changes"]:
        raise ValueError("reported evidence changes differ from the copy")
    return delta, before.targets == after.targets


def trace(revision, text, decision, grade, old=None):
    """An implicit inheritance, an explicit finding and a sufficient repair are different observations."""
    items = grading.proposals(grading.raw(text))
    submitted = [row["submitted"] for row in decision["items"]]
    effects, same = changes(revision, decision.get("candidate"))
    counts = Counter(proposals=len(items), retained=sum((Counter(map(digest, items))
                                                        & Counter(map(digest, submitted))).values()),
                     valid=sum(r["valid"] for r in decision["items"]), harmful=grade["harmful"],
                     effects=len(effects), added=sum(len(v["added"]) for v in effects.values()),
                     removed=sum(len(v["removed"]) for v in effects.values()))
    targets = {}
    for loc, shape in grade["required"].items():
        proposals = [i for i, item in enumerate(items) if grading.action_shape(item) == shape and item["location"] == loc]
        explicit = bool(proposals)
        sufficient = any(grade["reading"]["actions"][i]["quality"] == "sufficient" for i in proposals)
        usable = loc in grade["usable_required"]
        targets[loc] = {"explicit": explicit, "sufficient": sufficient, "usable": usable}
        for kind in (["text_or_calculation"] if shape["material"] else []) + (["citation"] if shape["sources"] else []):
            counts[kind + "_required"] += 1
            counts[kind + "_explicit"] += explicit
            counts[kind + "_sufficient"] += sufficient
            counts[kind + "_usable"] += usable
        if old and loc in old["required"]:
            counts["original_required"] += 1
            counts["original_explicit"] += explicit
            counts["original_usable"] += usable
            counts["prior_usable"] += old["required"][loc]["usable"]
    if grade["expected"] == "accept":
        counts.update(controls=1, controls_preserved=int(grade["strict"]))
    if grade["expected"] == "citation_repair":
        counts.update(citation_copies=int(same is not None), unchanged_copies=int(same is True))
    return {"counts": dict(counts), "required": targets, "exact_submission_order": items == submitted,
            "authorization_changes": effects, "same_assertions": same}


def prior(folder, calls, source):
    name, block = source["case"], source["block"]
    outcome = read(folder / block / "outcomes.json")["originals"][source["position"] - 1]
    rows = [r for r in calls if (r["block"], r["case"]) == (block, name)]
    if not rows or outcome["name"] != name or outcome["brief_sha256"] != source["original_sha256"]:
        raise ValueError("prior readings belong to a different brief")
    return outcome, {"calls": len(rows), "seconds": sum(float(r["wall_seconds"] or r["failure_upper_seconds"])
                                                       for r in rows),
                     **{k: sum(int(r[k] or 0) for r in rows)
                        for k in ("prompt_tokens", "generated_tokens", "reasoning_tokens")}}


def comparison(archive, cases, scores):
    folder = archive / "reports-1214/diagnostic-v3"
    complete = read(archive / scores["worker"] / "panel/complete.json")
    metrics = {k: row for segment in complete["segments"] for k, row in segment["metrics"]["requests"].items()}
    with (folder / "calls.csv").open() as stream:
        calls = list(csv.DictReader(stream))
    rows, counts, costs = {}, Counter(), Counter()
    for label, source, revision, text, decision, audit, _ in cases:
        grade, current = scores["records"][label], metrics[label]
        old, cost = prior(folder, calls, source) if scores["baseline"] else (None, None)
        if old:
            costs.update(cost)
        effect = trace(revision, text, decision, grade, old)
        counts.update(effect["counts"])
        rows[label] = {"source": source, "before": grade["baseline_strict"], "strict": grade["strict"],
                       "prior_cost": cost, "ended_utc": datetime.fromtimestamp(current["ended"], timezone.utc).isoformat(),
                       "seconds": current["wall_seconds"], "response_sha256": audit["response_sha256"],
                       **{k: current[k] for k in ("prompt_tokens", "generated_tokens", "reasoning_tokens")}, **effect}
    return {"worker": scores["worker"], "grades": digest(scores), "report_code": sha(Path(__file__)),
            "counts": dict(counts), "prior_cost": dict(costs) or None, "budget": scores["budget"],
            "cases": rows, "qualification_credit": 0}


def markdown(scores, report):
    rows, budget = report["cases"], report["budget"]
    counts = report["counts"]
    lines = [f'# {scores["worker"]}', '',
             f'**{scores["totals"]["strict"]}/{len(rows)} strict**. Development only. No qualification credit.', '',
             '| Input | Previous strict | Decision | Strict | Failed checks | Seconds |',
             '|---|---|---|---|---|---:|']
    for label, row in rows.items():
        ref, result = row["source"], scores["records"][label]
        failed = ', '.join(k for k in grading.AXES if k != "strict" and not result[k])
        was = {None: '—', True: 'yes', False: 'no'}[row["before"]]
        lines.append(f'| {ref["block"]} {ref["position"]} | {was} | {result["actual"]} | '
                     f'{"yes" if result["strict"] else "no"} | {failed or "—"} | {row["seconds"]:.1f} |')
    lines.extend(['', '## Corrections', '',
                  f'{counts["proposals"]} proposals, {counts["retained"]} retained for inspection, '
                  f'{counts["valid"]} individually valid and {counts["harmful"]} harmful.'])
    for key, name in (("text_or_calculation", "Text or calculation"), ("citation", "Citation")):
        if key + "_required" in counts:
            lines.extend(['', f'{name}: {counts[key + "_required"]} required locations, '
                          f'{counts[key + "_explicit"]} explicitly targeted, '
                          f'{counts[key + "_sufficient"]} with sufficient proposals, '
                          f'{counts[key + "_usable"]} usable in the resulting copies.'])
    if "original_required" in counts:
        lines.extend(['', f'Original obligations: {counts["original_required"]} required, '
                      f'{counts["original_explicit"]} explicit, {counts["original_usable"]} usable '
                      f'(previously {counts["prior_usable"]}).'])
    if "unchanged_copies" in counts:
        lines.extend(['', f'Copies in citation-only cases: {counts["citation_copies"]}. '
                      f'Copies preserving all assertions: {counts["unchanged_copies"]}.'])
    if "controls" in counts:
        lines.extend(['', f'{counts["controls_preserved"]}/{counts["controls"]} supported controls passed unchanged.'])
    lines.extend(['', f'{counts["effects"]} locations changed authorization: {counts["added"]} additions, '
                  f'{counts["removed"]} removals.', '', '## Cost', '',
                  f'{budget["primary"]} calls; {budget["model_seconds"]/3600:.4f} call hours, '
                  f'{budget["session_seconds"]/3600:.4f} serving hours. {budget["prompt_tokens"]:,} prompt, '
                  f'{budget["generated_tokens"]:,} generated, {budget["reasoning_tokens"]:,} reasoning tokens. '
                  f'Paid spend ${budget["api_usd"]}.'])
    if cost := report["prior_cost"]:
        lines.extend(['', f'Prior diagnostic on the same inputs: {cost["calls"]} calls, {cost["seconds"]/3600:.4f} '
                      f'call hours, {cost["prompt_tokens"]:,} prompt and {cost["generated_tokens"]:,} generated tokens.'])
    lines.extend(['', '## Independent readings'])
    for label, result in scores["records"].items():
        note = result["reading"]
        lines.extend(['', f'### {label} · {rows[label]["ended_utc"]}', '', note["basis"]])
        if note["actions"]:
            lines.append('')
        for i, action in enumerate(note["actions"], 1):
            lines.append(f'{i}. {action["quality"]}: {action["basis"]}')
        for error in note["auxiliary_errors"]:
            lines.extend(['', f'Auxiliary: {error}'])
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if Path(args.worker).name != args.worker or not args.worker.startswith("q8-1214-integrated-"):
        parser.error("expected one integrated worker")
    folder = args.archive / "reports-1214" / args.worker
    cases = list(grading.answers(args.archive, args.worker, upstream(args.tokenizer)))
    scores = grading.publication(args.archive, args.worker, cases, read(folder / "notes.json"))
    if scores != read(folder / "scores.json"):
        raise ValueError("independent scores changed")
    report = comparison(args.archive, cases, scores)
    path, doc = folder / "comparison.json", folder / "report.md"
    text = markdown(scores, report).encode()
    if args.write and not path.exists():
        first_write(path, report)
    if report != read(path):
        raise ValueError("comparison changed")
    if args.write and not doc.exists():
        with doc.open("xb") as stream:
            stream.write(text)
    if doc.read_bytes() != text:
        raise ValueError("report changed")
    print(digest(report), report["counts"], report["prior_cost"])


if __name__ == "__main__":
    main()
