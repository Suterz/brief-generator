"""The same one-brief workflow builds every live request and independently replays the raw receipts."""
from copy import deepcopy
from pathlib import Path
import time

from briefgen.contracts import check_brief, digest, read, save, verify_snapshots
from briefgen.runtime import sha
from scripts import research_q8_direct as direct
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_q8_audit import audit_call
from scripts.research_q8_capture import body, capture
from scripts.research_q8_crossover import CASES, REPO
from scripts.research_q8_inputs import MANIFEST, RUBRIC, check_packet, cohort, instructions, parsed, primary
from scripts.research_q8_plain import extraction_job, proof_gaps
from scripts.research_q8_plain_screen import check_inventory, collect_inventory, extraction_record, freeze
from scripts.research_q8_resolution import citation_copy, resolve


STAGES = {
    "first": ("controls", 437, False),
    "repeat": ("controls", 1437, True),
    "matched": ("matched", 437, False),
    "development": ("development", 437, False),
    "historical": ("historical", 437, False),
    "core": ("core", 1437, True),
}
DIRECT_STAGES = {"applications": ("controls", 437, False), **STAGES}


def implementation():
    """Fail closed on a change to executable research code or the pinned scientific policy."""
    paths = [p for directory in ("briefgen", "scripts") for p in (REPO / directory).rglob("*.py")]
    return digest({str(p.relative_to(REPO)): sha(p) for p in paths + [RUBRIC, MANIFEST]})


def plan(archive, stage, arm, *, originals=None, presentation=None):
    suite, seed, reverse = (DIRECT_STAGES if arm == direct.ARM else STAGES)[stage]
    users, key = cohort(archive, suite, originals=originals)
    if arm == direct.ARM:
        jobs, assigned = direct.workload(suite, users, stage == "applications")
    else:
        jobs, assigned = primary(suite, arm, users)
    if suite == "controls" and tuple(users) != CASES:
        raise ValueError("reference order changed")
    order = list(reversed(users)) if reverse else list(users)
    users = {case: users[case] for case in order}
    study = {"model": MODEL, "arm": arm, "stage": stage, "suite": suite, "seed": seed, "case_order": order,
             "jobs_sha256": digest(jobs), "messages_sha256": digest(users), "key_sha256": digest(key),
             "roles": assigned, "rubric": sha(direct.RUBRIC if arm == direct.ARM else RUBRIC),
             "implementation": implementation(),
             "retries": 0, "citation_rereview": stage in {"historical", "core"}}
    if presentation is not None:
        if arm != direct.ARM or presentation != "adjacent":
            raise ValueError("unselected request presentation")
        jobs = direct.adjacent_jobs(jobs)
        presented = digest(jobs)
        if presented != direct.ADJACENT_JOBS["applications" if stage == "applications" else suite]:
            raise ValueError("ordered primary workload changed")
        study.update(presentation=presentation, presented_jobs_sha256=presented,
                     presented_messages_sha256=digest({k: direct.adjacent(u) for k, u in users.items()}))
    return study, users, key, jobs


def isolated_bundle(source, original, amended, expected_sha256):
    if digest(source) != expected_sha256 or messages_for(whole_packet(source))[1] != original:
        raise ValueError("source bundle differs from the exact historical packet")
    revised = deepcopy(source)
    revised["brief"]["content"] = check_packet(amended)["complete_brief"]
    check_brief(revised["request"], revised["evidence"], revised["brief"], mechanical_only=True)
    if messages_for(whole_packet(revised))[1] != amended:
        raise ValueError("repaired historical packet differs from its isolated bundle")
    return revised


class Transactions:
    """Live mode uses one server. Audit mode has no server and reconstructs every request from scratch."""
    def __init__(self, folder, seed, *, temperature=1.0, call=None, model=None, tokenizer=None):
        if (call is None) == (model is None):
            raise ValueError("supply exactly one live or archived server")
        self.folder, self.seed, self.call = folder, seed, call
        self.temperature = temperature
        self.model, self.tokenizer = model, tokenizer
        self.calls, self.seals = {}, {}

    def invoke(self, label, messages, schema=None, *, extraction=False):
        if label in self.calls or Path(label).name != label:
            raise ValueError("duplicate request or invalid label")
        options = {"schema": schema, "seed": 437 if extraction else self.seed, "extraction": extraction,
                   "temperature": self.temperature}
        if self.call is not None:
            status = capture(self.call, label, messages, **options)
            self.calls[label] = digest(body(messages, **options))
        else:
            check = audit_call(self.folder, label, body(messages, **options), self.model, tokenizer=self.tokenizer)
            self.calls[label] = check
            status = read(self.folder / f"{label}.verification.json")
        text = ""
        if status["scorable"]:
            text = read(self.folder / f"{label}.response.json")["choices"][0]["message"]["content"]
        return status, text

    def seal(self, jobs, prefix):
        sealed = freeze(self.folder, jobs)
        acceptance = self.folder / f"{prefix}science-accepted.json"
        if self.call is not None:
            grade = collect_inventory(self.folder, sealed, prefix=prefix)
            if freeze(self.folder, jobs) != sealed:
                raise ValueError("scientific finals changed before extraction")
            save(acceptance, {"epoch": time.time(), "grades_sha256": grade})
        else:
            if read(self.folder / f"{prefix}science.json") != sealed:
                raise ValueError("scientific receipts differ from the sealed originals")
            inventory = read(self.folder / f"{prefix}science-grades.json")
            check_inventory(sealed, inventory)
            grade = digest(inventory)
        signal = read(self.folder.parent / f"{prefix}science-ready.json")
        accepted = read(acceptance)
        if (signal["science_sha256"] != digest(sealed) or accepted["grades_sha256"] != grade
                or accepted["epoch"] < signal["epoch"]):
            raise ValueError("science notification differs from the seal")
        self.seals[prefix] = {"science_sha256": digest(sealed), "grades_sha256": grade,
                              "ready": signal["epoch"], "accepted": accepted["epoch"]}

    def bundle(self, root, case, ref, original, amended):
        path = self.folder / f"{case}.original-bundle.json"
        if self.call is not None:
            folder = root / read(MANIFEST)[ref["variant"]][ref["topic"]]
            source = read(folder / "bundle.json")
            verify_snapshots(source["evidence"], folder / "retrieval")
            save(path, source)
        source = read(path)
        return isolated_bundle(source, original, amended, ref["bundle_sha256"])


def review(users, jobs, assigned, arm, write_single, transactions, *, prefix="", screen=False, ordered=False):
    """No grading key, prior answers or case IDs in the messages. No retries on incomplete executions."""
    answers, science = {}, {}
    for case, user in users.items():
        answers[case] = {}
        presented = direct.adjacent(user) if ordered else user
        for role in assigned[case]:
            job = jobs[f"{case}.{role}"]
            label = prefix + case.replace("/", ".") + "." + role
            if job["input"][1:] != [presented]:
                raise ValueError("expected the exact presentation of one complete brief")
            status, final = transactions.invoke(label, job["input"], job.get("schema"))
            if arm == "C":
                science[label] = {**job, "role": role, "case": case, "seed": transactions.seed}
                answers[case][role] = final
            elif arm == direct.ARM:
                answers[case][role] = direct.parse(job, role, status, final)
            else:
                answers[case][role] = parsed(arm, role, job, status, final.strip())
    if science:
        transactions.seal(science, prefix)
    results = {}
    for case, user in users.items():
        base = prefix + case.replace("/", ".") + "."
        tasks = answers[case]
        index = None
        if arm == "C":
            if not all(tasks.values()):
                results[case] = {"disposition": "incomplete", "edits": {}, "targets": {},
                                 "extraction": {"skipped": "incomplete scientific execution"}}
                continue
            job = extraction_job(tasks)
            label = base + "extract"
            status, text = transactions.invoke(label, job["input"], job["schema"], extraction=True)
            response = sha(transactions.folder / f"{label}.response.json") if status["scorable"] else None
            packet = check_packet(user)
            index = extraction_record(status, text.strip(), tasks, packet, response)
            if "candidate" not in index:
                results[case] = {"disposition": "incomplete", "edits": {}, "targets": {}, "extraction": index}
                continue
            # Keep a faithful transcription of an incomplete primary answer intact for its own grade.
            tasks = deepcopy(index["candidate"]["tasks"])
            for role, task in tasks.items():
                gaps = proof_gaps(packet, role, answers[case][role])
                if gaps:
                    errors = [task["protocol_error"]] if task.get("protocol_error") else []
                    task.update(verified=False, protocol_error="; ".join([*errors, *gaps]))

        def submit(stage, messages, schema):
            if len(messages) != 3 or messages[1] != user:
                raise ValueError("follow-up did not preserve the exact original packet")
            status, text = transactions.invoke(base + stage, messages, schema)
            return status, text.strip()

        result = resolve(user, tasks, arm, submit, write_single=write_single, screen=screen)
        if index is not None:
            result["extraction"] = index
        results[case] = result
    return results


def workflow(study, users, key, jobs, transactions, *, originals=None):
    """The independent key is used only to authenticate a historical bundle after the model's decision."""
    arm, single = study["arm"], study["write_single"]
    ordered = "presentation" in study
    if ordered and (arm != direct.ARM or study["presentation"] != "adjacent"
                    or digest(users) != study["messages_sha256"] or digest(jobs) != study["presented_jobs_sha256"]):
        raise ValueError("changed originals or ordered primary jobs")
    results = review(users, jobs, study["roles"], arm, single, transactions,
                     screen=study.get("stage") == "applications", ordered=ordered)
    revised = {}
    for case, result in results.items():
        if result["disposition"] != "citation_repair":
            continue
        try:
            copy = citation_copy(users[case], result)
        except ValueError as error:
            result["citation_error"] = str(error)
            continue
        result["citation_copy"] = copy
        if study["citation_rereview"]:
            result["bundle"] = transactions.bundle(originals, case, key[case], users[case], copy)
            revised[case] = copy
    if revised:
        fresh, roles = direct.jobs_for(revised) if arm == direct.ARM else instructions(arm, revised)
        if ordered:
            fresh = direct.adjacent_jobs(fresh)
        rerun = review(revised, fresh, roles, arm, single, transactions, prefix="citation-", ordered=ordered)
        for case, row in rerun.items():
            results[case]["rereview"] = row
    return results
