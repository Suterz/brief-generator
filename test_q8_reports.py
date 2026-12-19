from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import digest, read, save
from briefgen.runtime import sha
from scripts.research_q8_metrics import summarize, transaction
from scripts.research_q8_reports import ab, complete, decoding, plain, publish, transcription
from scripts.research_q8_scoring import score_record
from test_q8_plain_audit import fixture
from test_q8_scoring import LOC, sample
from test_q8_telemetry import LOG


def applications(root, run, *, miss=False):
    path = root / run
    path.mkdir()
    reviews, rows, groups, grades = {}, [], {"A": [], "B": []}, {}
    for arm, request in ab.ORDER:
        case = request.removesuffix(".applications")
        label = arm + "." + request.replace("/", ".")
        uid = f"{run}-{label}"
        audit = {"response_sha256": uid, "execution": True, "contract": "pass", "raw_id": uid,
                 "final_sha256": uid, "reasoning_sha256": uid, "request_sha256": label,
                 "rendered_sha256": label, "upstream_ids_sha256": label}
        obs = transaction(path, label, [], [])
        obs.update(attempted_generation=True, status="complete", execution_verified=True, reasoning_tokens=20,
                   wall_seconds=21, artifacts={".response.json": uid})
        rows.append(obs)
        groups[arm].append(obs)
        gap = miss and arm == "B" and case == ab.CASES[1]
        defect = case in ab.TARGETS and not gap
        findings = ([{"kind": "material_correction", "location": ab.TARGETS[case], "replacement": "Use the condition."}]
                    if defect else [])
        reviews[label] = {"case": case, "arm": arm, "audit": audit, "measurement": obs,
                          "task": {"verified": True, "findings": findings}}
        grades[label] = {"basis": "Scope | premise", "response_sha256": uid, "premises": not gap, "evidence": True,
                         "unnecessary": False, "compatible": True, "science": "incorrect" if gap else "correct",
                         "judgment": "material_correction" if defect else "accept",
                         "locations": [ab.TARGETS[case]] if defect else [],
                         "repair": "sufficient" if defect else "missing" if gap else "none"}
    memory = {"peak_rss_gib": 42, "peak_vram_mib": 128, "peak_process_swap_gib": 0, "peak_host_swap_gib": 1,
              "min_host_available_gib": 18}
    study = {"run": run, "reviews": reviews, "order": list(reviews), "costs": {k: summarize(v) for k, v in groups.items()},
             "sessions": {run: {"summary": summarize(rows), "api_usd": 0, "server_memory": memory,
                                "load_seconds": 17, "elapsed_seconds_including_waits": 200}}}
    assessment = {"study_sha256": digest(study), "grader": "reader", "reviews": grades}
    save(path / "study.json", study)
    save(path / "grades.json", assessment)
    save(path / "scores.json", ab.evaluate(study, assessment))


class ReportTests(TestCase):
    def test_usable_draft_in_ungrounded_review_and_excluded_draft_remain_visible(self):
        with TemporaryDirectory() as tmp:
            archive = Path(tmp)
            root = archive / "reports-1214"
            root.mkdir()
            names = ["archives", ab.POSTBOOT, "q8-1214-ab-unit"]
            for name in names:
                applications(root, name)
            path = root / names[-1]
            study, grades = read(path / "study.json"), read(path / "grades.json")
            grades["reviews"]["B.fresh.dev-07.applications"]["evidence"] = False
            label = "B.history.brief-07.applications"
            study["reviews"][label].update(
                final='{"findings":[{"location":"example/result[1]","replacement":"Excluded suggestion."}]}',
                task={"verified": False, "findings": [], "protocol_error": "Invalid witness."})
            grades["reviews"][label]["repair"] = "insufficient"
            grades["study_sha256"] = digest(study)
            save(path / "study.json", study)
            save(path / "grades.json", grades)
            save(path / "scores.json", ab.evaluate(study, grades))
            out = root / "first"
            publish(archive, names, out)
            page = (out / (names[-1] + ".md")).read_text()
            self.assertIn("B 2/4 strict, 1/2 sufficient drafts", page)
            self.assertIn("insufficient | no | no | Excluded suggestion.", page)
            self.assertIn("sufficient | yes | no | Use the condition.", page)
            self.assertIn("Invalid witness.", page)
            totals = read(out / "execution.json")["runs"][names[-1]]["grades"]["B"]
            self.assertEqual((totals["sufficient_raw_proposals"], totals["sufficient"]), (1, 0))

    def test_unrecorded_generation_in_server_log_is_visible_without_adding_invented_call_costs(self):
        with TemporaryDirectory() as tmp:
            archive = Path(tmp)
            root = archive / "reports-1214"
            root.mkdir()
            name = "q8-1214-ab-example"
            names = ["archives", ab.POSTBOOT, name]
            for run in names:
                applications(root, run)
            log = archive / name / "panel/model.log"
            log.parent.mkdir(parents=True)
            log.write_text("".join(LOG.replace("task 0", f"task {i}") for i in range(9)))
            path = root / name
            study = read(path / "study.json")
            study["sessions"][name]["session_sha256"] = {"model.log": sha(log)}
            grades = dict(read(path / "grades.json"), study_sha256=digest(study))
            save(path / "study.json", study)
            save(path / "grades.json", grades)
            save(path / "scores.json", ab.evaluate(study, grades))
            out = root / "first"
            self.assertEqual(publish(archive, names, out)["calls"], 16)
            self.assertIn("9 server launches for 8 client calls", (out / (name + ".md")).read_text())
            self.assertIn(f"| {name} | 8 | 9 | 9 | 0 | 1 |", (out / "index.md").read_text())

    def test_completion_counts_keep_order_and_distinguish_fresh_citation_calls(self):
        call = {"completion_counts": {"difference": 0}}
        second = {"completion_counts": {"difference": 5}}
        study = {"records": {"history/brief": {"calls": {"applications": call, "extract": {}}},
                             "citation-history/brief": {"calls": {"applications": second}}},
                 "order": ["history.brief.applications", "history.brief.extract", "citation-history.brief.applications"]}
        values = decoding(study)
        self.assertEqual(list(values), study["order"][::2])
        self.assertEqual([v["difference"] for v in values.values()], [0, 5])
        self.assertEqual(decoding({"phase": "applications", "audits": {"test": second}, "order": ["test"]}),
                         {"test": {"difference": 5}})

    def test_historical_calls_excluded_and_one_science_regression_visible_despite_verification(self):
        with TemporaryDirectory() as tmp:
            archive = Path(tmp)
            root = archive / "reports-1214"
            root.mkdir()
            names = ["archives", ab.POSTBOOT, "q8-1214-ab-unit"]
            for name in names:
                applications(root, name, miss=name == names[-1])
            out = root / "first"
            costs = publish(archive, names, out)
            self.assertEqual((costs["attempts"], costs["reasoning_tokens"], costs["call_seconds"]), (16, 320, 336))
            data = read(out / "execution.json")["runs"][names[-1]]
            self.assertEqual(data["grades"]["B"]["verified"], 4)
            self.assertEqual(data["grades"]["B"]["strict"], 3)
            self.assertEqual(data["scientific_regressions"], ["B.history.brief-07.applications"])
            self.assertIn("B.history.brief-07.applications", (out / "index.md").read_text())
            self.assertIn("Scope &#124; premise", (out / "archives.md").read_text())
            with self.assertRaisesRegex(ValueError, "fresh edition"):
                publish(archive, names, out)
            with self.assertRaisesRegex(ValueError, "once"):
                publish(archive, [*names, names[-1]], root / "duplicate")
            save(root / names[-1] / "scores.json", {"strict": 4})
            with self.assertRaisesRegex(ValueError, "published grades"):
                publish(archive, names, root / "changed")
            self.assertFalse((root / "changed").exists())

    def test_c_reports_science_separately_from_fidelity(self):
        study, grades = fixture(True)
        for row in study["science"].values():
            row["basis"] = "Read with the source."
        study["prior"] = "earlier"
        next(iter(study["science"].values()))["science"] = "incorrect"
        grades["study_sha256"] = digest(study)
        result, text, _ = transcription(study, plain.evaluate(study, grades))
        self.assertIn("11/12 correct scientific reviews; 6/6 faithful extractions; screen failed", result)
        self.assertIn("under reversal", text[-1])

    def test_sole_editorial_draft_and_regressed_role_are_shown(self):
        user, ref, record, grade = sample(draft="Specify the reading.")
        previous = {"reviews": {"earlier": deepcopy(grade)}}
        grade["roles"]["bindings"]["science"] = "incorrect"
        grade["edits"][LOC].update(drafts=["editorial"], quality="editorial")
        proposal = "Record a value of 25."
        record["result"]["initial"]["tasks"]["explanations"]["application_observations"] = [
            {"location": "example/result[0]", "replacement": proposal}]
        excluded = {"role": "explanations", "location": "example/result[0]", "text": proposal}
        grade.update(record_sha256=digest(record), unused_drafts=[{
            "draft_sha256": digest(excluded), "quality": "insufficient", "basis": "Proposes an incorrect number."}])
        row = score_record(user, ref, record, grade)
        cfg = {"arm": "A", "case_order": ["now"], "seed": 437, "write_single": False, "citation_rereview": False}
        match = {"case": "now", "prior_run": "old", "prior_case": "earlier", "role": "bindings",
                 "same_request": True, "same_reasoning": False, "same_final": False}
        study = {"config": cfg, "records": {"now": record}, "repeats": {"now.bindings": match}}
        summary = {"strict": 0, "cases": 1, "valid_accepted": 0, "sufficient_material": 0, "sufficient_citation": 0,
                   "science": 0, "matched": 1, "targets": 1, "false_accepts": 0}
        scores = {"clean": False, "accounting": True, "outcomes": {"now": row}, "summary": summary}
        result, text, delta = complete(study, {"reviews": {"now": grade}}, scores, {"old": (study, previous, {})})
        self.assertIn("blocked", result)
        self.assertIn("editorial", "\n".join(text))
        self.assertIn("Specify the reading.", "\n".join(text))
        self.assertIn("Proposals considered for edits", "\n".join(text))
        self.assertIn("Proposals excluded from final edits", "\n".join(text))
        self.assertIn("Record a value of 25.", "\n".join(text))
        self.assertTrue(delta["now.bindings"]["scientific_regression"])
