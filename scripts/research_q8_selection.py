"""Recompute the bounded migration comparison and freeze the candidate for complete reviews."""
import argparse
from pathlib import Path
import sys

from briefgen.contracts import canonical, digest, read
from briefgen.runtime import sha
from scripts import research_q8_comparison as ab, research_q8_plain_audit as plain
from scripts.fetch_deepseek_1214 import DIRECTORY
from scripts.research_q8_audit import upstream
from scripts.research_q8_crossover import CASES, POSTBOOT
from scripts.research_q8_installation import check_mapping, installation
from scripts.research_q8_plain_screen import sufficient_draft
from scripts.research_q8_protocol import implementation


def station_tokenizer(archive):
    """A separate, pinned CPU tokenizer for the workstation audit; leave the writer environment intact."""
    folder = archive / "offline-1214"
    library = folder / "tokenizers"
    inventory = {p.relative_to(folder).as_posix(): sha(p) for p in library.rglob("*") if p.is_file()}
    if digest(inventory) != "886a06c5c07e110879021176282c50635ae04fdae87dc0bc23495dd455f31ca4":
        raise ValueError("expected the verified tokenizers 0.21.4 library")
    sys.path.insert(0, str(folder))
    try:
        tokenizer = upstream(folder / "1214-tokenizer.json")
        import tokenizers
        if tokenizers.__version__ != "0.21.4" or Path(tokenizers.__file__).resolve().parent != library.resolve():
            raise ValueError("offline audit loaded an unexpected tokenizer")
        return tokenizer
    finally:
        sys.path.pop(0)


def metadata(archive, name):
    if not name.startswith("q8-install-1214-") or Path(name).name != name:
        raise ValueError("expected a completed 1214 installation")
    mirror = archive / name / "metadata"
    return mirror if mirror.is_dir() else archive.parent / "models" / DIRECTORY


def session_identity(folder):
    live, info, finish = (read(folder / f"{f}.json") for f in ("runtime", "environment", "finished"))
    return {"boot": info["boot"], "pid": live["pid"], "model_sha256": digest(live["model"]),
            "start": info["started_epoch"], "end": finish["end_epoch"],
            "runtime_sha256": sha(folder / "runtime.json"), "finished_sha256": sha(folder / "finished.json")}


def fresh(sessions, ids, current, calls):
    """Exclude reused servers, overlapping runs and copied completions, including cross-stage reuse."""
    if current["end"] <= current["start"] or not current["pid"] or not current["boot"]:
        raise ValueError("invalid serving session")
    for old in sessions:
        if ((old["boot"], old["pid"]) == (current["boot"], current["pid"])
                or old["runtime_sha256"] == current["runtime_sha256"] or old["end"] > current["start"]):
            raise ValueError("the session was reused or overlapped an earlier session")
    observed = [row.get("raw_id") for row in calls if row["response_sha256"] is not None]
    if any(not v or v in ids for v in observed) or len(observed) != len(set(observed)):
        raise ValueError("a generation ID is missing or repeats an earlier response")
    return set(observed)


def graded(archive, run, study, *, transcription=False):
    """Read only independent assessments matching an exact replay of the underlying raw evidence."""
    folder = archive / "reports-1214" / run
    if canonical(study) != canonical(read(folder / "study.json")):
        raise ValueError(f"{run}: inspection changed")
    if transcription:
        grades = read(folder / "extraction-grades.json")
        scores = plain.evaluate(study, grades)
    else:
        grades = read(folder / "grades.json")
        scores = ab.evaluate(study, grades)
    if canonical(scores) != canonical(read(folder / "scores.json")):
        raise ValueError(f"{run}: independent score does not replay")
    return scores


def ranking(scores, initial, extension, science):
    """A writer can supply teaching text. It cannot recover unsound science or a lost finding."""
    rows = {}
    for arm in "AB":
        totals = scores["summary"][arm]
        passed = all(totals[k] == len(CASES) for k in ("execution", "verified", "science", "grounded", "target_match"))
        rows[arm] = {"eligible": passed, "sufficient": totals["sufficient"], "application_scores": totals}
    if initial["screen_passed"] != (extension is not None):
        raise ValueError("extend C exactly when its independent application screen passes")
    repairs = sum(sufficient_draft(science[f"{case.replace('/', '.')}.applications"]) for case in ab.TARGETS)
    rows["C"] = {"eligible": bool(initial["screen_passed"] and extension["screen_passed"]),
                 "sufficient": repairs, "application_screen": initial["screen_passed"],
                 "remaining_screen": extension["screen_passed"] if extension else None}
    # The complete passes decide qualification. Rank eligible diagnostics by usable drafts,
    # breaking an application tie with deterministic parsing and then fewer inference stages.
    order = sorted((arm for arm in rows if rows[arm]["eligible"]), key=lambda arm: (-rows[arm]["sufficient"], arm))
    return rows, order


def comparison(archive, tokenizer, runs):
    install, crossover, applications = (runs[k] for k in ("install", "ab", "applications"))
    remaining = runs.get("remaining")
    directory = metadata(archive, install)
    package = installation(archive / install, directory=directory)
    if package["after"] != POSTBOOT:
        raise ValueError("the 1214 download must follow the original reference")
    sessions, identities, controls, grades = [], set(), {}, {}
    for name in ("archives", POSTBOOT, crossover):
        study = ab.inspect(archive, name, tokenizer)
        scores = graded(archive, name, study)
        grades[name] = scores
        controls[name] = {k: row["audit"] for k, row in study["reviews"].items()}
        if name == "archives":
            identities.update(row["raw_id"] for row in controls[name].values())
        else:
            session = session_identity(archive / name / "panel")
            identities.update(fresh(sessions, identities, session, controls[name].values()))
            sessions.append(session)
        if name == crossover:
            if name in {"archives", POSTBOOT}:
                raise ValueError("a fresh 1214 crossover is required")
            check_mapping(archive / name / "panel", directory)
    if sessions[0]["end"] > package["finished_epoch"]:
        raise ValueError("unmatched installation chronology")
    phases = [applications] + ([remaining] if remaining else [])
    for index, name in enumerate(phases):
        study = plain.inspect(archive, name, tokenizer, prior=applications if index else None)
        grades[name] = graded(archive, name, study, transcription=True)
        controls[name] = study["audits"]
        if not index:
            science = study["science"]
        elif read(archive / applications / "panel/extraction-grades.json") != read(
                archive / "reports-1214" / applications / "extraction-grades.json"):
            raise ValueError("C did not extend the independently graded first screen")
        folder = archive / name / "panel"
        session = session_identity(folder)
        check_mapping(folder, directory)
        identities.update(fresh(sessions, identities, session, controls[name].values()))
        sessions.append(session)
    if len({s["model_sha256"] for s in sessions[1:]}) != 1:
        raise ValueError("different serving profiles on the 1214 arms")
    count = sum(len(v) for k, v in controls.items() if k != "archives")
    if count > 21 or (count - 8) > 13:
        raise ValueError("diagnostic budget exceeded")
    rows, order = ranking(grades[crossover], grades[applications], grades.get(remaining), science)
    return {"runs": runs, "install_sha256": digest(package), "sessions": sessions,
            "diagnostic_attempts": count, "raw_ids": sorted(identities), "ranking": order, "arms": rows,
            "scores": {k: digest(v) for k, v in grades.items()},
            "applications": {arm: {case: controls[applications if arm == "C" else crossover][
                ("" if arm == "C" else arm + ".") + case.replace("/", ".") + ".applications"]
                for case in CASES} for arm in "ABC"}}


def select(summary, arm, write_single, basis):
    if not summary["ranking"] or arm != summary["ranking"][0]:
        raise ValueError("no eligible leading diagnostic for this choice; review the failures")
    if type(write_single) is not bool or not basis.strip() or (
            summary["arms"][arm]["sufficient"] < len(ab.TARGETS) and not write_single):
        raise ValueError("freeze the writer policy and address any insufficient raw draft before scoring")
    return {"arm": arm, "write_single": write_single, "basis": basis, "comparison": summary,
            "implementation": implementation()}


def verify_selection(archive, tokenizer, selection):
    result = comparison(archive, tokenizer, selection["comparison"]["runs"])
    if selection != select(result, selection["arm"], selection["write_single"], selection["basis"]):
        raise ValueError("changed comparison, reviewer implementation or repair policy")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", required=True, type=Path)
    cli.add_argument("--tokenizer", type=Path)
    for phase in ("install", "ab", "applications", "remaining"):
        cli.add_argument("--" + phase, required=phase != "remaining")
    cli.add_argument("--arm", choices=tuple("ABC"))
    cli.add_argument("--sole", choices=("direct", "writer"))
    cli.add_argument("--basis")
    cli.add_argument("--out", type=Path, help="new selection receipt outside the raw runs")
    args = cli.parse_args()
    pins = {k: getattr(args, k) for k in ("install", "ab", "applications", "remaining") if getattr(args, k)}
    tokenizer = upstream(args.tokenizer) if args.tokenizer else station_tokenizer(args.archive)
    summary = comparison(args.archive, tokenizer, pins)
    print("Diagnostic attempts", summary["diagnostic_attempts"], "eligible candidates", summary["ranking"])
    for arm, row in summary["arms"].items():
        measure = "strict application corrections" if arm in "AB" else "sufficient application drafts"
        print(arm, "eligible", row["eligible"], measure, row["sufficient"])
    if args.out:
        if not args.arm or not args.sole or not args.basis:
            cli.error("supply the candidate, single-draft policy and independent rationale")
        selection = select(summary, args.arm, args.sole == "writer", args.basis)
        ab.write(args.out, selection)
        print("Selected for complete review:", digest(selection))


if __name__ == "__main__":
    main()
