"""Compare the two completed science panels, using both original parsers offline.

Run as `python -m integrated_pair` from each generating checkout, with this
analysis directory on PYTHONPATH. The two replays must produce the same report.
No model, action selection, changed grades or replacement attempts.
"""
from collections import Counter
import argparse
import json
from pathlib import Path
import subprocess

from briefgen import reviewer_integrated as reviewer
from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts import research_q8_integrated as experiment
from scripts.research_q8_diagnostic_ledger import first_write

if __package__:
    from . import integrated_report as reporting
else:
    import integrated_report as reporting


ARMS = {
    "science": "82497d9c95fc251b647b7a5de94888145b2bb6c7",
    "science-relations": "d58153abb1635a6d302034482d4e2464f1648cd4",
}
AXES = ("execution", "science", "grounded", "educational", "faithful", "strict")


def replay(revision, final, saved, *, comparisons):
    """The first parser needs a string. Encode just the comparison list reversibly."""
    answer = reporting.grading.raw(final)
    if saved["final_sha256"] != digest(final) or saved["revision"] != revision.revision:
        raise ValueError("decision does not belong to this submission")
    if comparisons:
        encoded = canonical(answer["basis"]).decode()
        wire = canonical({**answer, "basis": encoded}).decode()
    else:
        wire = final
    decision = reviewer.decide(revision, wire, execution=saved["execution"])
    if decision["final_sha256"] != digest(wire):
        raise ValueError("replay did not inspect the supplied text")
    if comparisons:
        if decision["basis"] != encoded:
            raise ValueError("comparison text changed")
        decision.update(basis=json.loads(encoded), final_sha256=digest(final))
    if decision != saved:
        raise ValueError("decision, actions or resulting copy changed across parsers")
    return {"original": digest(final), "text_basis_replay": digest(wire), "decision": digest(saved),
            "questions": len(answer["unresolved"]), "comparisons": len(answer["basis"]) if comparisons else 0}


def measures(record, actions, coverage):
    locations = {a["location"] for a in actions}
    return {**{k: int(record[k]) for k in AXES},
            "controls_passed": int(record["strict"] and record["expected"] == "accept"),
            "required": len(record["required"]), "proposals": len(actions), "locations": len(locations),
            "necessary_locations_proposed": len(locations & record["required"].keys()),
            "sufficient_targets": sum(t["sufficient"] if "sufficient" in t else t["verified_sufficient"]
                                      for t in coverage.values()),
            "usable": sum(t["usable"] for t in coverage.values()),
            "unnecessary": sum(not a["warranted"] for a in actions), "harmful": sum(a["harmful"] for a in actions)}


def compare(archive, tokenizer):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=experiment.REPO, text=True).strip()
    if head not in ARMS.values() or subprocess.check_output(["git", "status", "--porcelain"], cwd=experiment.REPO):
        raise ValueError("run in a clean generating checkout")
    names = {k: f"q8-1214-integrated-{k}-{v[:7]}" for k, v in ARMS.items()}
    reports = archive / "reports-1214"
    # A comparison is available only after both sets of independent readings and scores.
    scores = {k: read(reports / name / "scores.json") for k, name in names.items()}
    comparisons = {k: read(reports / name / "comparison.json") for k, name in names.items()}
    own = next(k for k, v in ARMS.items() if head == v)
    cases = list(reporting.grading.answers(archive, names[own], tokenizer))
    verified = reporting.grading.publication(archive, names[own], cases, read(reports / names[own] / "notes.json"))
    if verified != scores[own] or reporting.comparison(archive, cases, verified) != comparisons[own]:
        raise ValueError("native results differ from the publication")
    totals = {k: Counter() for k in ("direct", *ARMS)}
    rows, previous = {}, reports / "diagnostic-v3"
    publication = read(previous / "publication.json")["reports"]
    ids = set()
    for label, source, revision, *_ in cases:
        rel = source["block"] + "/outcomes.json"
        if sha(previous / rel) != publication[rel]:
            raise ValueError("changed diagnostic results")
        prior = read(previous / rel)["originals"][source["position"] - 1]
        if prior["brief_sha256"] != source["original_sha256"] or prior["name"] != source["case"]:
            raise ValueError("different diagnostic input")
        base = measures(prior, prior["proposals"], prior["required"])
        totals["direct"].update(base)
        out = rows[label] = {"source": source, "direct": base}
        for key, name in names.items():
            grade, row = scores[key]["records"][label], comparisons[key]["cases"][label]
            path, = (archive / name / "panel").glob(f"session-*/{label}.response.json")
            folder = path.parent
            request = read(folder / f"{label}.request-wire.json")
            response = read(path)
            saved = read(folder / f"{label}.decision.json")
            final = response["choices"][0]["message"].get("content") or ""
            if (grade["source"] != source or row["source"] != source or grade["expected"] != prior["expected"]
                    or grade["required"].keys() != prior["required"].keys() or response["id"] in ids
                    or digest(final) != grade["reading"]["final_sha256"]):
                raise ValueError("different input, obligation or response")
            ids.add(response["id"])
            if key == "science" and own == "science-relations":
                original = experiment.body(reviewer.messages(revision), schema=reviewer.schema_for(revision))
                if original != request:
                    raise ValueError("restoring the original basis changed another request field")
            detail = replay(revision, final, saved, comparisons=key == "science-relations")
            actions = grade["reading"]["actions"]
            metrics = measures(grade, actions, row["required"])
            counts = {k: detail[k] for k in ("questions", "comparisons")}
            totals[key].update({**metrics, **counts})
            out[key] = {**metrics, **detail, "request": digest(request),
                        "user": digest(request["messages"][1:]), "actual": grade["actual"],
                        "unnecessary_at": [a["location"] for a in actions if not a["warranted"]],
                        **{k: row[k] for k in ("seconds", "prompt_tokens", "generated_tokens", "reasoning_tokens")}}
        left, right = (out[k] for k in ARMS)
        if left["user"] != right["user"] or left["request"] == right["request"]:
            raise ValueError("different learner packets or missing intervention")
        out["repeated_unnecessary"] = sorted(set(left["unnecessary_at"]) & set(right["unnecessary_at"]))
    return {"code": sha(Path(__file__)), "generators": ARMS, "cases": rows, "qualification_credit": 0,
            "scores": {k: digest(v) for k, v in scores.items()}, "totals": totals,
            "cost": {"direct": comparisons["science"]["prior_cost"],
                     **{k: scores[k]["budget"] for k in ARMS}}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "tokenizer", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    record = compare(args.archive, reporting.upstream(args.tokenizer))
    if not args.out.exists():
        first_write(args.out, record)
    if read(args.out) != record:
        raise ValueError("generating checkouts disagree")
    print(digest(record), record["totals"])
