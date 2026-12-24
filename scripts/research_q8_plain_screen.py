"""Bounded C diagnostic. Freeze independent science inventories before decoding on the same server."""
import argparse
import json
import os
from pathlib import Path
import select
import sys
import time

from briefgen.contracts import canonical, digest, read, save
from briefgen.runtime import sha
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_local_task_transfer import final_text
from scripts.research_q8_capture import body, capture
from scripts.research_q8_comparison import grounded
from scripts.research_q8_crossover import CASES, PIN, REPO, prepare, session
from scripts.research_q8_plain import KINDS, check_observations, extraction_job, mentioned, passages, plain_plan, transcribe
from scripts.research_task_architecture import SCOPES, joined


PLAIN_SHA = "4cb01cb345153251d9e3f8888960f564b19b9f8058edf55b95860951c022d8ef"
RUBRIC = REPO / "agent-context/q8-1214-rubric.md"
REVERSE = (CASES[1],)


def jobs_for(archive, phase):
    controls = prepare(archive)
    packets = {case: controls["A"][case + ".applications"]["request"]["messages"][1] for case in CASES}
    jobs, assigned = plain_plan(packets)
    if digest(jobs) != PLAIN_SHA or not all(tuple(roles) == tuple(SCOPES) for roles in assigned.values()):
        raise ValueError("C scientific instructions, cases or responsibilities changed")
    labels = {f"{case}.{role}".replace("/", "."): {"case": case, "role": role, **jobs[f"{case}.{role}"]}
              for case in CASES for role in SCOPES if (role == "applications") == (phase == "applications")}
    return packets, labels


def science_record(folder, label, job):
    status = read(folder / f"{label}.verification.json")
    response = folder / f"{label}.response.json"
    wire = folder / f"{label}.request-wire.json"
    if wire.read_bytes() != canonical(body(job["input"], seed=job.get("seed", 437))):
        raise ValueError("scientific input differs from the frozen request")
    paths = [folder / f"{label}.{suffix}" for suffix in
             ("request-wire.json", "input.json", "preflight.json", "response.json", "verification.json", "json")]
    files = {path.name: sha(path) for path in paths if path.is_file()}
    row = {"hashes": files, "case": job["case"], "role": job["role"],
           "execution": status["status"], "scorable": status["scorable"], "passages": {}}
    if status["scorable"]:
        if len(files) != len(paths):
            raise ValueError("incomplete scientific receipt")
        message = read(response)["choices"][0]["message"]
        row["passages"] = passages(job["role"], message["content"])
        row["final_sha256"] = digest(message["content"])
    return row


def freeze(folder, jobs):
    records = {label: science_record(folder, label, job) for label, job in jobs.items()}
    return {"rubric": sha(RUBRIC), "jobs": digest(jobs), "records": records,
            "session": {name: sha(folder / name) for name in (
                "study.json", "runtime.json", "environment.json", "loaded.json", "native-probes.json")}}


def sufficient_draft(grade):
    return grade["repair"] == "sufficient" and any(
        obs["kind"] == "material" and obs.get("replacements") for obs in grade["observations"])


def check_inventory(seal, inventory):
    """Require independent observations for every original final, including scientific errors."""
    if (inventory.get("science_sha256") != digest(seal) or not inventory.get("grader", "").strip()
            or inventory.get("reviews", {}).keys() != seal["records"].keys()):
        raise ValueError("independent science inventory missing or bound to another run")
    for label, row in seal["records"].items():
        grade = inventory["reviews"][label]
        grounded(grade)  # Record negative assessments as well as positive ones before extraction.
        if grade["science"] not in {"correct", "incorrect", "unresolved", "incomplete"} or not grade["basis"].strip():
            raise ValueError(f"{label}: missing independent scientific assessment")
        if grade["repair"] not in {"sufficient", "insufficient", "missing", "unnecessary", "none"}:
            raise ValueError(f"{label}: missing independent repair assessment")
        if not row["scorable"] and (grade["science"] != "incomplete" or grade["observations"]):
            raise ValueError(f"{label}: unscorable execution cannot supply findings")
        covered = set()
        original = row["passages"]
        order = sorted(original, key=lambda key: int(key[1:]))
        final = "".join(original[k] for k in order)
        if row["scorable"] and digest(final) != row["final_sha256"]:
            raise ValueError(f"{label}: passages do not reconstruct the scientific final")
        for obs in grade["observations"]:
            refs = obs["passages"]
            if (not isinstance(refs, list) or not refs or len(set(refs)) != len(refs)
                    or not set(refs) <= original.keys() or obs["kind"] not in KINDS or not obs["basis"].strip()):
                raise ValueError(f"{label}: observations require a type, passages and independent basis")
            covered.update(refs)
            lines = [original[k] for k in order if k in refs]
            for key in ("location", "source"):
                if key in obs and (not obs[key] or not any(mentioned(obs[key], line) for line in lines)):
                    raise ValueError(f"{label}: inventory {key} missing from the cited passages")
            drafts = obs.get("replacements", [])
            if not isinstance(drafts, list):
                raise ValueError(f"{label}: proposed teaching text must be a list")
            for text in drafts + ([obs["source_quote"]] if "source_quote" in obs else []):
                if not isinstance(text, str) or not text.strip() or text not in final or text not in "".join(lines):
                    raise ValueError(f"{label}: inventory quote or proposal differs from the cited passages")
        if covered != original.keys():
            raise ValueError(f"{label}: independent inventory does not cover the exact scientific final")
        if grade["repair"] == "sufficient" and not sufficient_draft(grade):
            raise ValueError(f"{label}: cannot credit a missing material draft")


def publish(folder, inventory, *, prefix=""):
    """Signal the waiting research process. No grade or original packet goes to the extractor."""
    if prefix not in {"", "citation-"}:
        raise ValueError("unknown science round")
    check_inventory(read(folder / f"{prefix}science.json"), inventory)
    with (folder / f"{prefix}science-grades.json").open("xb") as stream:
        stream.write(canonical(inventory) + b"\n")
    with os.fdopen(os.open(folder / f"{prefix}graded.fifo", os.O_WRONLY | os.O_NONBLOCK), "wb") as pipe:
        pipe.write(digest(inventory).encode())


def collect_inventory(folder, seal, *, prefix=""):
    if prefix not in {"", "citation-"}:
        raise ValueError("unknown science round")
    fifo = folder / f"{prefix}graded.fifo"
    os.mkfifo(fifo, 0o600)
    fd = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
    try:
        save(folder / f"{prefix}science.json", seal)
        save(folder.parent / f"{prefix}science-ready.json", {"epoch": time.time(), "science_sha256": digest(seal)})
        # No polling. Bound the workstation lease if the independent reviewer becomes unavailable.
        if not select.select([fd], [], [], 3 * 3600)[0]:
            raise TimeoutError("independent inventory was unavailable; preserved science and released GPU")
        pin = os.read(fd, 256).decode()
        inventory = read(folder / f"{prefix}science-grades.json")
        if digest(inventory) != pin:
            raise ValueError("inventory differs from the reviewer's submission")
        check_inventory(seal, inventory)
        return pin
    finally:
        os.close(fd)
        fifo.unlink()


def prior_science(folder, archive):
    _, jobs = jobs_for(archive, "applications")
    seal = freeze(folder, jobs)
    finished = read(folder / "finished.json")
    inventory = read(folder / "science-grades.json")
    check_inventory(seal, inventory)
    fidelity = read(folder / "extraction-grades.json")
    captures = read(folder / "extractions.json")
    if (read(folder / "science.json") != seal or finished["science_grades_sha256"] != digest(inventory)
            or finished["extraction_sha256"] != sha(folder / "extractions.json")
            or finished["extraction_calls"] != len(CASES) or fidelity["extraction_sha256"] != finished["extraction_sha256"]
            or not fidelity["grader"].strip() or fidelity["reviews"].keys() != captures.keys()
            or not all(item["science"] == "correct" and grounded(item) for item in inventory["reviews"].values())
            or not all(item["faithful"] is True and item["basis"].strip() for item in fidelity["reviews"].values())
            or not all(item.get("scorable") and item.get("tasks", {}).get("applications", {}).get("verified")
                       for item in captures.values())):
        raise ValueError("application extension needs complete, correct and faithfully transcribed science")
    return seal["records"]


def verified_prior(folder, archive):
    """Before a further nine requests, replay the first phase and its independent scoring on this host."""
    from scripts.research_q8_plain_audit import inspect
    from scripts.research_q8_selection import graded, station_tokenizer

    name = folder.parent.name
    if folder.resolve() != (archive / name / "panel").resolve():
        raise ValueError("the initial C screen must be in the local archive")
    previous = prior_science(folder, archive)
    study = inspect(archive, name, station_tokenizer(archive))
    scores = graded(archive, name, study, transcription=True)
    if (not scores["screen_passed"] or study["records"] != previous
            or digest(read(folder / "extraction-grades.json")) != scores["grading_sha256"]):
        raise ValueError("initial C assessment did not independently pass")
    return previous


def extract(call, label, finals, packet):
    job = extraction_job(finals)
    status = capture(call, label, job["input"], schema=job["schema"], extraction=True)
    text = final_text(call.out, label) if status["scorable"] else ""
    response = sha(call.out / f"{label}.response.json") if status["scorable"] else None
    return extraction_record(status, text, finals, packet, response)


def extraction_record(status, text, finals, packet, response):
    """Reconstruct the submitted index independently of a live server, including both failure stages."""
    row = {"roles": list(finals), "finals": {role: digest(text) for role, text in finals.items()},
           "scorable": status["scorable"], "status": status["status"], "grading": "pending"}
    if not status["scorable"]:
        return row
    row["response_sha256"] = response
    try:
        obs = transcribe(text, finals)
    except (KeyError, ValueError) as error:
        row["transcription_error"] = str(error)
        return row
    row["transcript"] = obs
    try:
        tasks = check_observations(obs, packet, tuple(finals))
    except (KeyError, ValueError) as error:
        row["validation_error"] = str(error)
    else:
        if len(tasks) == 1:
            row["tasks"] = tasks
        else:
            row["candidate"] = joined(tasks)
    return row


def run(root, out, phase, prior):
    archive = root / "reviewer-v8"
    packets, jobs = jobs_for(archive, phase)
    applications = phase == "applications"
    previous = {} if applications else verified_prior(prior, archive)
    with session(root, out, MODEL) as call:
        save(out / "study.json", {"phase": phase, "controls": PIN, "scientific_plan": PLAIN_SHA,
                                  "rubric": sha(RUBRIC), "order": list(jobs), "prior": str(prior) if prior else None,
                                  "prior_records": digest(previous), "budget": 4 if applications else 9})
        for label, job in jobs.items():
            capture(call, label, job["input"])
        seal = freeze(out, jobs)
        pin = collect_inventory(out, seal)
        if freeze(out, jobs) != seal:
            raise ValueError("scientific receipts changed during independent grading")
        records = {**previous, **seal["records"]}
        results = {}
        orders = [(case, False) for case in CASES] + ([] if applications else [(case, True) for case in REVERSE])
        roles = ("applications",) if applications else tuple(SCOPES)
        for case, reverse in orders:
            order = roles[::-1] if reverse else roles
            rows = {role: records[f"{case}.{role}".replace("/", ".")] for role in order}
            label = case.replace("/", ".") + (".reverse" if reverse else ".extract")
            if any(not row["scorable"] for row in rows.values()):
                results[label] = {"skipped": "incomplete scientific execution"}
            else:
                finals = {role: "".join(row["passages"].values()) for role, row in rows.items()}
                if any(digest(finals[role]) != row["final_sha256"] for role, row in rows.items()):
                    raise ValueError("original reviewer text changed")
                results[label] = extract(call, label, finals, json.loads(packets[case]["content"]))
            save(out / "extractions.json", results)
    save(out / "finished.json", {"end_epoch": time.time(), "science_grades_sha256": pin,
                                 "extraction_sha256": sha(out / "extractions.json"), "grading": "pending",
                                 "science_calls": len(jobs),
                                 "extraction_calls": sum("skipped" not in row for row in results.values())})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--phase", choices=("applications", "remaining"))
    cli.add_argument("--prior", type=Path)
    cli.add_argument("--submit-inventory", action="store_true", help="read independent inventory on stdin")
    cli.add_argument("--citation-round", action="store_true", help="submit a fresh citation-copy inventory")
    args = cli.parse_args()
    os.umask(0o077)
    if args.submit_inventory:
        publish(args.out, json.load(sys.stdin), prefix="citation-" if args.citation_round else "")
    elif args.citation_round or not args.phase or (args.phase == "remaining") != bool(args.prior):
        cli.error("choose a phase, with --prior only for the remaining roles")
    else:
        run(args.root, args.out, args.phase, args.prior)


if __name__ == "__main__":
    main()
