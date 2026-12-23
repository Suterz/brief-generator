from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read, save
from briefgen.runtime import process_identity
from scripts import research_q8_qualification as q, research_q8_reports as reports
from scripts import research_q8_targeted as targeted
from scripts.research_holistic import messages_for
from scripts.research_q8_capture import expected_text
from scripts.research_q8_inputs import check_packet, instructions
from scripts.research_q8_metrics import HOST_ZONE
from scripts.research_q8_plain_audit import FIDELITY
from scripts.research_q8_plain_screen import publish
from test_q8_plain import GROUNDED
from test_q8_protocol import CHECKS, CLEAR
from test_q8_resolution import LOC, READING, fixture


class QualificationTests(TestCase):
    """Exercise capture to grading in a temporary fixture with a local test double for inference."""

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = self.root / "reviewer-v8"
        self.name = "q8-1214-unit"
        self.worker = self.archive / self.name
        self.worker.mkdir(parents=True)
        self.panel = self.worker / "panel"
        self.report = self.archive / "reports-1214" / self.name
        self.model = {"model": q.MODEL}
        self.pid = os.getpid()
        self.identity = process_identity(self.pid)
        self.selection = {"comparison": {"runs": {"install": "q8-install-1214-test"}, "raw_ids": [],
                                         "sessions": [{"pid": self.pid + 1, "boot": self.identity[0], "end": 0,
                                                       "runtime_sha256": "prior", "model_sha256": digest(self.model)}]}}
        self.basis = "The sole record s1 reports 50, while the conclusion says 25."
        self.proposal = {"kind": "material", "passages": ["F01"], "location": LOC, "source": "s1",
                         "source_quote": READING, "replacements": [READING]}
        for which in ("read_session", "check_mapping", "previous_stages", "workload", "session"):
            self.enterContext(patch.object(q, which))
        q.session.side_effect = self.server
        q.read_session.return_value = self.model
        q.check_mapping.return_value = {}
        q.previous_stages.return_value = [], {}
        self.enterContext(patch("builtins.print"))
        self.enterContext(patch.dict("scripts.research_q8_scoring.COUNTS", {"unit": (0, 1, 0, 3)}))

    @contextmanager
    def server(self, root, out, model):
        out.mkdir()
        save(out / "runtime.json", {"model": self.model, "pid": self.pid})
        save(out / "environment.json", {"revision": "unit", "started_epoch": time.time(), "api_usd": 0,
                                         "boot": self.identity[0]})
        save(out / "load.json", {"startup_seconds_including_weight_verification": 0.01})
        for label in ("loaded", "native-probes"):
            save(out / f"{label}.json", {"unit": True})
        stamp = datetime.now(HOST_ZONE).strftime("%Y/%m/%d %H:%M:%S.%f")
        (out / "gpu-memory.csv").write_text(f"{stamp},0,888,2048\n")
        save(out / "host-memory.jsonl", {"epoch": time.time(), "VmRSS": 8192, "VmSwap": 0,
                                         "SwapFree": 128, "SwapTotal": 128})
        yield SimpleNamespace(out=out, runtime_pid=self.pid, endpoint="fixture", identity=self.model)

    def run_case(self, arm, *, competing=False, temperature=None, ordered=False):
        users = {"probe": fixture()[0]}
        if ordered:
            packet = check_packet(users["probe"])
            packet["complete_brief"]["example"] = {
                "assumptions": "Assume a calibrated scale.", "limits": "This illustrates a measurement.",
                "origin": ["s1"], "result": READING, "scenario": "The scale was checked.", "steps": ["step-1"]}
            for field in ("assumptions", "limits", "scenario", "result"):
                packet["citation_map"][f"example/{field}[0]"] = packet["citation_map"][LOC]
            users["probe"] = messages_for(packet)[1]
            self.enterContext(patch.dict("scripts.research_q8_scoring.COUNTS", {"unit": (0, 1, 0, 4)}))
        key = {"probe": {"expected": "material_correction", "subject": "scale"}}
        direct = arm == q.direct.ARM
        jobs, roles = q.direct.jobs_for(users) if direct else instructions(arm, users)
        config = {"stage": "development", "suite": "unit", "arm": arm, "seed": 437, "roles": roles,
                  "case_order": list(users), "messages_sha256": digest(users), "key_sha256": digest(key),
                  "earlier": [], "write_single": not direct, "citation_rereview": False}
        if temperature is not None:
            config["temperature"] = temperature
        if ordered:
            config.update(presentation="adjacent", jobs_sha256=digest(jobs),
                          presented_messages_sha256=digest({"probe": q.direct.adjacent(users["probe"])}))
            self.enterContext(patch.dict(q.direct.JOBS, unit=digest(jobs)))
            jobs = q.direct.adjacent_jobs(jobs)
            self.enterContext(patch.dict(q.direct.ADJACENT_JOBS, unit=digest(jobs)))
            config["presented_jobs_sha256"] = digest(jobs)
        batch = config, users, key, jobs
        q.workload.return_value = batch
        cmd = ["scripts.research_q8_qualification", "--stage", config["stage"]]
        save(self.worker / "launch.json", {"revision": "unit", "cmd": cmd, "pid": self.pid,
                                          "identity": self.identity})
        save(self.worker / "started.json", {"cmd": cmd, "epoch": time.time()})
        (self.worker / "worker.pid").write_text(str(self.pid))
        (self.worker / "run.log").write_text("fixture\n")
        observations = [self.proposal, {"kind": "clear", "passages": ["E01"]}, {"kind": "clear", "passages": ["B01"]}]
        if direct:
            finding = {"location": LOC, "source": "s1", "source_quote": READING, "reason": self.basis,
                       "replacement": READING}
            replies = [json.dumps({"basis": self.basis, "unresolved": [], "findings": [finding] if n == 0 else []})
                       for n in range(len(jobs))]
            if competing:
                second = {"location": LOC, "source": "s1", "reason": self.basis, "replacement": "The scale read 50."}
                replies[1] = json.dumps({"basis": self.basis, "unresolved": [], "findings": [second]})
                replies.append(json.dumps({"action": "edit", "justification": self.basis, "replacement": READING}))
            self.enterContext(patch.object(q, "server_tasks", return_value={"issues": []}))
        elif arm == "A":
            replies = [CHECKS + f'CONTRADICTED|{LOC}|s1|"{READING}"|{self.basis}|{READING}', CLEAR, CLEAR]
        else:
            replies = [f"{LOC} contradicts facts/f1 in s1, “{READING}” Replace with: {READING}",
                       f"Compare facts/f1 with {LOC}. No inference changes.",
                       f"Both facts/f1 and {LOC} cite s1. No citation changes.", json.dumps({"observations": observations})]
        if not direct:
            replies.extend(["KEEP|candidate-1|" + self.basis,
                            json.dumps({"action": "edit", "justification": self.basis, "replacement": READING})])
        answers = iter(enumerate(replies))

        def submit(fds, *_):
            seal = read(self.panel / "science.json")
            grades = {label: {**GROUNDED, "science": "correct", "basis": self.basis,
                              "repair": "sufficient" if n == 0 else "none",
                              "observations": [{**observations[n], "basis": self.basis}]}
                      for n, label in enumerate(jobs)}
            publish(self.panel, {"science_sha256": digest(seal), "grader": "unit", "reviews": grades})
            return fds, [], []

        def tokenize(text, **kw):
            if ordered and text == "PRIVATE TRACE":
                return SimpleNamespace(ids=[1] * 51)
            if ordered and text.startswith("</think>```json"):
                return SimpleNamespace(ids=[2] * 39)
            return SimpleNamespace(ids=[0, 128799, 31, 128803, 47, 128804, 128822 if text.endswith("</think>") else 128821])

        def api(_, path, data):
            if path == "/apply-template":
                return {"prompt": expected_text(data, data.get("temperature") == 0)}
            return {"tokens": tokenize(data["content"]).ids}

        def generate(_, data, timeout):
            n, text = next(answers)
            off = arm == "C" and n == len(jobs)
            self.assertEqual(data["temperature"], 0 if off else config.get("temperature", 1.0))
            if off:
                self.assertNotIn("complete_brief", str(data))
                self.assertTrue((self.panel / "science-accepted.json").exists())
            self.assertNotIn("probe", str(data))
            self.assertEqual(timeout, 4200)
            return {"id": f"fixture-{n}", "choices": [{"finish_reason": "stop", "message": {
                "content": text, "reasoning_content": "" if off else "PRIVATE TRACE"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 90,
                          "completion_tokens_details": {"reasoning_tokens": 0 if off else 51}}}

        with patch("scripts.research_q8_capture.api", side_effect=api), \
                patch("scripts.diagnose_reasoning.completion", side_effect=generate) as calls, \
                patch("scripts.research_q8_plain_screen.select.select", side_effect=submit):
            q.execute(self.root, self.panel, self.selection, batch)
        if direct:
            (self.panel / "model.log").write_text("server\n")
        self.assertEqual(calls.call_count, len(replies))
        save(self.worker / "ended.json", {"epoch": time.time(), "code": 0})
        (self.worker / "exit-code").write_text("0\n")
        tokenizer = SimpleNamespace(encode=tokenize)
        q.audit(self.archive, self.name, tokenizer)
        study = read(self.report / "study.json")
        self.assertNotIn("PRIVATE TRACE", json.dumps(study))
        record = study["records"]["probe"]
        self.assertEqual(record["result"]["edits"][LOC]["replacement"], READING)
        self.assertEqual(record["costs"]["calls"], len(replies))
        self.assertEqual(record["costs"]["reasoning_tokens"], 51 * (len(replies) - int(arm == "C")))
        grade = {"record_sha256": digest(record), "basis": self.basis, "compatible": True,
                 "premises": True, "evidence": True, "unnecessary": False,
                 "roles": {role: {"science": "correct", "basis": self.basis} for role in roles["probe"]},
                 "objections": {"candidate-1": {"action": "KEEP", "basis": self.basis}},
                 "edits": {LOC: {"quality": "sufficient", "drafts": ["sufficient"], "basis": self.basis}}}
        if arm == "C":
            grade["extraction"] = {**dict.fromkeys(FIDELITY, True), "faithful": True, "basis": self.basis,
                                   "response_sha256": record["calls"]["extract"]["response_sha256"]}
        if direct:
            grade.update(objections={}, educational=True, faithful=True, auxiliary_errors=[])
            if competing:
                grade["edits"][LOC]["drafts"].append("sufficient")
        grades = {"grader": "unit", "study_sha256": digest(study), "reviews": {"probe": grade}}
        save(self.report / "grades.json", grades)
        q.audit(self.archive, self.name, tokenizer, grading=True)
        self.assertTrue(read(self.report / "scores.json")["clean"])
        return study, grades, users, key, tokenizer

    def test_direct_live_replay_retains_one_draft_and_requires_server_agreement(self):
        study, grades, users, key, _ = self.run_case(q.direct.ARM)
        self.assertEqual(len(study["order"]), 3)
        self.assertEqual(study["records"]["probe"]["result"]["edits"][LOC]["method"], "sole")
        study["measurements"]["server_tasks"]["issues"].append("truncated")
        grades["study_sha256"] = digest(study)
        self.assertFalse(q.score(study, users, key, grades)["clean"])

    def test_ordered_capture_replay_and_scoring_bind_both_messages_and_keep_the_writer_unchanged(self):
        study, grades, users, key, tok = self.run_case(q.direct.ARM, competing=True, ordered=True)
        original = users["probe"]
        presented = q.direct.adjacent(original)
        record = study["records"]["probe"]
        self.assertEqual(record["user_sha256"], digest(original))
        self.assertEqual(record["presented_sha256"], digest(presented))
        self.assertNotEqual(presented, original)
        self.assertEqual(len(study["order"]), 5)
        for label in study["order"]:
            wire = read(self.panel / f"{label}.request-wire.json")
            self.assertEqual(wire["messages"][1], original if label.endswith("repair-01") else presented)
        self.assertTrue(q.score(study, users, key, grades)["clean"])
        for row, field in ((record, "presented_sha256"), (record, "user_sha256"),
                           (record["calls"]["applications"], "request_sha256"),
                           (study["config"], "presented_messages_sha256"),
                           (study["config"], "presented_jobs_sha256"), (study["config"], "jobs_sha256")):
            old = row[field]
            row[field] = digest("other")
            grades["reviews"]["probe"]["record_sha256"] = digest(record)
            grades["study_sha256"] = digest(study)
            with self.assertRaises(ValueError):
                q.score(study, users, key, grades)
            row[field] = old
        record["calls"]["applications"]["completion_counts"]["difference"] = 1
        grades["reviews"]["probe"]["record_sha256"] = digest(record)
        grades["study_sha256"] = digest(study)
        self.assertFalse(q.score(study, users, key, grades)["clean"])
        path = self.panel / "probe.applications.request-wire.json"
        wire = read(path)
        wire["messages"][1] = original
        save(path, wire)
        with self.assertRaisesRegex(ValueError, "different wire body"):
            q.audit(self.archive, self.name, tok, grading=True)

    def test_ordered_attempts_cannot_retry_skip_or_relabel_a_stage(self):
        name = "q8-1214-ordered-applications-first"
        current = self.archive / name
        current.mkdir()
        q.first_ordered_attempt(self.archive, current, "applications", [])
        with self.assertRaises(ValueError):
            q.first_ordered_attempt(self.archive, current, "first", [])
        with self.assertRaises(ValueError):
            q.first_ordered_attempt(self.archive, current, "applications", [name])
        other = self.archive / "q8-1214-ordered-applications-again"
        other.mkdir()
        with self.assertRaises(ValueError):
            q.first_ordered_attempt(self.archive, other, "applications", [])
        with self.assertRaises(ValueError):
            q.first_ordered_attempt(self.archive, current, "applications", [])

    @patch.object(q, "direct_candidate", return_value={"arm": q.direct.ARM, "write_single": False})
    def test_ordered_selection_requires_frozen_graded_evidence_and_excludes_prior_ids(self, _):
        root = self.archive / "reports-1214"
        name = "q8-1214-direct-applications-e70a4a0"
        folder = root / name
        folder.mkdir(parents=True)
        (root / "edition-12").mkdir()
        session = {"boot": "prior", "pid": 1, "start": 3, "end": 7}
        call = {"response_sha256": "reply", "raw_id": "excluded"}
        study = {"session": session, "records": {"probe": {"calls": {"applications": call}}}}
        scores = {"study_sha256": digest(study), "grading_sha256": digest({"reader": "independent"})}
        edition = {"order": [name], "runs": {name: {"scores_sha256": digest(scores)}}}
        save(root / "edition-12/execution.json", edition)
        with self.assertRaisesRegex(ValueError, "unchanged control"):
            q.ordered_candidate(self.archive, {})
        self.enterContext(patch.object(q, "ORDER_EVIDENCE", digest(edition)))
        save(folder / "scores.json", scores)
        save(folder / "study.json", study)
        save(folder / "grades.json", {"reader": "independent"})
        selection = q.ordered_candidate(self.archive, {})
        self.assertEqual(selection["excluded_ids"], ["excluded"])
        self.assertEqual(selection["excluded_sessions"], [session])
        self.assertEqual(selection["presentation"], "adjacent")
        self.assertFalse(selection["write_single"])
        save(folder / "grades.json", {"reader": "changed"})
        with self.assertRaisesRegex(ValueError, "earlier direct evidence"):
            q.ordered_candidate(self.archive, {})

    def test_selected_temperature_applies_to_all_direct_roles_and_writer_on_capture_and_replay(self):
        study, grades, _, _, tok = self.run_case(q.direct.ARM, competing=True, temperature=0.7)
        self.assertEqual(study["order"][-1], "probe.repair-01")
        self.assertEqual(len(study["order"]), 4)
        for label in study["order"]:
            request = read(self.panel / (label + ".request-wire.json"))
            self.assertEqual((request["temperature"], request["seed"]), (0.7, 437))
            self.assertNotIn("reasoning_effort", request)
            self.assertEqual(read(self.panel / (label + ".preflight.json"))["rendered_reasoning_effort"], 50)
        scores = read(self.report / "scores.json")
        with patch.object(reports, "server_tasks", return_value={
                "launches": 4, "released": 4, "truncated": 0, "timed_eval_seconds": 0, "issues": []}):
            summary, page, _ = reports.report(self.name, (study, grades, scores), {}, self.archive)
        self.assertIn("temperature 0.7", summary["title"])
        self.assertIn("temperature 0.7", page)
        wire = self.panel / "probe.repair-01.request-wire.json"
        wire.write_bytes(wire.read_bytes().replace(b'"temperature":0.7', b'"temperature":1.0'))
        with self.assertRaisesRegex(ValueError, "different wire body"):
            q.audit(self.archive, self.name, tok, grading=True)

    def test_targeted_control_changes_one_token_and_cannot_qualify_a_review(self):
        self.check_targeted("effort")

    def test_temperature_preserves_all_tokens_and_cannot_qualify_a_review(self):
        self.check_targeted("temperature")

    def test_temperature_requires_the_graded_effort_failure_on_the_same_reference(self):
        reference = {"clean": False}
        config = {"reference_scores_sha256": digest(reference)}
        folder = self.archive / "reports-1214" / targeted.EFFORT_RUN
        folder.mkdir(parents=True)
        case = "fresh/dev-07"
        save(folder / "study.json", {"run": targeted.EFFORT_RUN, "diagnostic": config})
        save(folder / "grades.json", {"reviews": {case: {"unnecessary": True}}})
        result = {"accounting": True, "outcomes": {case: {"locations": ["example/limits[0]"]}}}
        save(folder / "scores.json", result)
        self.enterContext(patch.object(targeted, "EFFORT_PLAN", digest(config)))
        self.enterContext(patch.object(targeted, "cohort", return_value=({}, {})))
        replay = self.enterContext(patch.object(targeted, "score", return_value=result))
        self.assertEqual(targeted.effort_result(self.archive, reference), digest(result))
        with self.assertRaisesRegex(ValueError, "effort failure"):
            targeted.effort_result(self.archive, {"clean": True})
        for fault in ({"accounting": False}, {"outcomes": {case: {"locations": ["example/result[0]"]}}}):
            replay.return_value = {**result, **fault}
            with self.assertRaisesRegex(ValueError, "effort failure"):
                targeted.effort_result(self.archive, reference)
            save(folder / "scores.json", replay.return_value)
            with self.assertRaisesRegex(ValueError, "effort failure"):
                targeted.effort_result(self.archive, reference)

    def check_targeted(self, change):
        case, role = "sample/brief", "recorded_facts"
        label = "sample.brief.recorded_facts"
        users = {case: fixture()[0]}
        key = {case: {"expected": "material_correction", "subject": "scale"}}
        job = q.direct.jobs_for(users)[0][case + "." + role]
        high = change == "effort"
        ids = [0, 128799, 2, 3, 4, 5, 6, 7, 2402 if high else 1328, 128803, 12, 128804, 128821]
        tokenizer = SimpleNamespace(encode=lambda text, **kw: SimpleNamespace(ids=ids))
        original = targeted.body(job["input"], schema=job["schema"], seed=1437)
        before = {"prompt": expected_text(original, False), "rendered_reasoning_effort": 50,
                  "token_ids": ids[:8] + [1328] + ids[9:]}
        for fault in ({"token_ids": ids[:-1]}, {"token_ids": ids[:8] + [2402] + ids[9:]},
                      {"prompt": before["prompt"] + " "}, {"rendered_reasoning_effort": 75}):
            with self.assertRaisesRegex(ValueError, "unmatched"):
                targeted.matched(job, {**before, **fault}, tokenizer, change=change)
        with self.assertRaises(ValueError):
            targeted.matched(job, before, tokenizer, change="both")
        request, expected = targeted.matched(job, before, tokenizer, change=change)
        wire = {**original, **({"reasoning_effort": "high"} if high else {"temperature": 0.7})}
        self.assertEqual(request, wire)
        self.assertEqual(expected, {"token_ids": ids, "rendered_reasoning_effort": 75 if high else 50})
        controls = {label: (job, request, expected)}
        old = {"session": self.selection["comparison"]["sessions"][0], "raw_ids": ["prior-id"],
               "records": {case: {"calls": {role: {"response_sha256": "original"}}}}}
        settings = {"reference": "prior", "reference_scores_sha256": digest({}), "order": [label],
                    "effort": 75 if high else 50, "temperature": wire["temperature"], "seed": 1437,
                    "pins": {label: {"request": digest(request), "tokens": digest(ids), "before": "original"}}}
        for method in ("session", "read_session", "check_mapping"):
            self.enterContext(patch.object(targeted, method, getattr(q, method)))
        self.enterContext(patch.object(targeted, "ROLES", {case: role}))
        self.enterContext(patch.object(targeted, "server_tasks", return_value={"issues": []}))
        cmd = ["scripts.research_q8_targeted"]
        save(self.worker / "launch.json", {"revision": "unit", "cmd": cmd, "pid": self.pid, "identity": self.identity})
        save(self.worker / "started.json", {"cmd": cmd, "epoch": time.time()})
        (self.worker / "worker.pid").write_text(str(self.pid))
        (self.worker / "run.log").write_text("fixture\n")
        finding = {"location": LOC, "source": "s1", "source_quote": READING, "reason": self.basis,
                   "replacement": READING}
        text = json.dumps({"basis": self.basis, "unresolved": [], "findings": [finding]})
        response = {"id": "new", "choices": [{"finish_reason": "stop", "message": {
            "content": text, "reasoning_content": "PRIVATE TRACE"}}],
            "usage": {"prompt_tokens": len(ids), "completion_tokens": 81, "completion_tokens_details": {
                "reasoning_tokens": 31}}}
        with patch("scripts.research_q8_capture.api", side_effect=[
                {"prompt": expected_text(request, False)}, {"tokens": ids}]), \
                patch("scripts.diagnose_reasoning.completion", return_value=response) as submit:
            targeted.execute(self.root, self.panel, settings, controls, self.root)
        submit.assert_called_once_with("fixture", wire, 4200)
        (self.panel / "model.log").write_text("server\n")
        save(self.worker / "ended.json", {"epoch": time.time(), "code": 0})
        (self.worker / "exit-code").write_text("0\n")
        study = targeted.inspect(self.worker, settings, controls, old, self.root, tokenizer)
        self.assertNotIn("PRIVATE TRACE", json.dumps(study))
        record = study["records"][case]
        draft = {"role": role, "location": LOC, "text": READING}
        grade = {**GROUNDED, "record_sha256": digest(record), "basis": self.basis, "science": "correct",
                 "faithful": True, "educational": True, "auxiliary_errors": [],
                 "drafts": [{"draft_sha256": digest(draft), "quality": "sufficient", "basis": self.basis}]}
        grades = {"grader": "unit", "study_sha256": digest(study), "reviews": {case: grade}}
        scores = targeted.score(study, grades, users, key)
        self.assertEqual(scores["passed"], 1)
        self.assertTrue(scores["accounting"])
        self.assertNotIn("clean", scores)
        earlier = {"prior": (old, {"reviews": {case: {"roles": {role: {"science": "incorrect"}}}}}, {})}
        result, lines, delta = reports.targeted(study, grades, scores, earlier)
        self.assertIn("diagnostic only", result)
        self.assertIn(READING, "\n".join(lines))
        self.assertEqual(delta[label]["science"], ["incorrect", "correct"])
        if not high:
            prior = targeted.EFFORT_RUN
            old["measurements"] = study["measurements"]
            earlier[prior] = (study, {}, {"passed": 0})
            config = {**settings, "prior_intervention": prior, "prior_scores_sha256": digest(earlier[prior][2])}
            trial = {**study, "diagnostic": config}
            _, text, _ = reports.targeted(trial, grades, scores, earlier)
            self.assertIn("Temperature 0.7", "\n".join(text))
            earlier[prior][2]["passed"] = 1
            with self.assertRaisesRegex(ValueError, "prior intervention"):
                reports.targeted(trial, grades, scores, earlier)
        self.assertFalse(targeted.score(study, grades, users, {case: {"expected": "accept"}})["passed"])
        grade["drafts"][0]["quality"] = "insufficient"
        self.assertFalse(targeted.score(study, grades, users, key)["passed"])
        grade["drafts"] = []
        with self.assertRaisesRegex(ValueError, "draft"):
            targeted.score(study, grades, users, key)
        with self.assertRaisesRegex(ValueError, "repeats"):
            targeted.inspect(self.worker, settings, controls, {**old, "raw_ids": ["new"]}, self.root, tokenizer)
        if not high:
            folder = self.archive / "reports-1214" / targeted.EFFORT_RUN
            folder.mkdir(parents=True)
            save(folder / "study.json", {"session": old["session"], "records": study["records"]})
            settings["prior_intervention"] = targeted.EFFORT_RUN
            save(self.panel / "study.json", settings)
            with self.assertRaisesRegex(ValueError, "repeats"):
                targeted.inspect(self.worker, settings, controls, old, self.root, tokenizer)

    def test_report_replays_direct_role_order_without_reordering_competing_drafts(self):
        study, grades, users, key, _ = self.run_case(q.direct.ARM, competing=True)
        self.enterContext(patch.dict(reports.DIRECT_STAGES, {"development": ("unit", 437, False)}))
        self.enterContext(patch.object(reports, "cohort", return_value=(users, key)))
        rec = study["records"]["probe"]
        self.assertNotEqual(list(rec["result"]["checked"]["tasks"]), rec["roles"])
        loaded, _, scores = reports.load(self.report.parent, self.name)
        self.assertEqual(digest(loaded), digest(study))
        self.assertTrue(scores["clean"])
        rec = loaded["records"]["probe"]
        target = rec["result"]["targets"][LOC]
        self.assertEqual([d["roles"] for d in target["replacement_options"]], [["recorded_facts"], ["explanations"]])
        for field in ("findings", "replacement_options"):
            with self.subTest(field=field):
                target[field].reverse()
                grades["study_sha256"] = digest(loaded)
                grades["reviews"]["probe"]["record_sha256"] = digest(rec)
                save(self.report / "study.json", loaded)
                save(self.report / "grades.json", grades)
                self.assertFalse(q.score(loaded, users, key, grades)["outcomes"]["probe"]["targets"])
                with self.assertRaisesRegex(ValueError, "published grades"):
                    reports.load(self.report.parent, self.name)
                target[field].reverse()
        rec["result"]["checked"]["tasks"]["extra"] = {"verified": True, "findings": []}
        save(self.report / "study.json", loaded)
        with self.assertRaisesRegex(ValueError, "checked tasks"):
            reports.load(self.report.parent, self.name)

    def test_live_and_replay_require_exact_records_grades_and_accounting(self):
        study, grades, users, key, tok = self.run_case("A")
        with self.assertRaises(FileExistsError):
            q.audit(self.archive, self.name, tok, grading=True)
        study["measurements"]["server_memory"]["peak_process_swap_gib"] = None
        grades["study_sha256"] = digest(study)
        self.assertFalse(q.score(study, users, key, grades)["clean"])
        path = self.panel / "results.json"
        save(path, {})
        with self.assertRaisesRegex(ValueError, "replay differs"):
            q.audit(self.archive, self.name, tok, grading=True)

    def test_plain_inventory_must_precede_extraction_on_the_same_server(self):
        study, _, _, _, tok = self.run_case("C")
        self.assertEqual(len(study["seals"]), 1)
        seal = study["seals"][""]
        with self.assertRaisesRegex(ValueError, "preceded independent"):
            q.science_order({"": {**seal, "accepted": time.time()}}, study["measurements"]["requests"])
        path = self.panel / "science-accepted.json"
        save(path, {**read(path), "epoch": 0})
        with self.assertRaisesRegex(ValueError, "notification differs"):
            q.audit(self.archive, self.name, tok, grading=True)


class PromotionTests(TestCase):
    def test_four_role_diagnostics_are_bounded_and_cannot_skip_a_predecessor(self):
        name = "q8-1214-materiality-unit"
        for trial, previous in [("control", []), ("adjacent", []), ("control", [name, name]),
                                ("materiality", ["q8-1214-adjacent-unit"]),
                                ("control", ["a", "b", "c"]), ("both", [])]:
            with self.assertRaises(ValueError):
                targeted.prepare(None, None, trial=trial, previous=previous)
        good = {"accounting": True, "passed": 4, "outcomes": {c: {"execution": True} for c in targeted.FOUR}}
        missed = {**good, "passed": 3}
        self.assertEqual(targeted.next_trial("materiality", missed), "adjacent")
        self.assertIsNone(targeted.next_trial("adjacent", missed))
        for trial in ("materiality", "adjacent"):
            self.assertEqual(targeted.next_trial(trial, good), "control")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                targeted.next_trial(trial, {**good, "accounting": False})
        for grades in (missed, good):
            self.assertIsNone(targeted.next_trial("control", grades))
        with TemporaryDirectory() as tmp:
            archive = Path(tmp)
            worker = archive / name
            worker.mkdir()
            targeted.first_attempt(archive, worker, "materiality", [])
            retry = archive / "q8-1214-materiality-retry"
            retry.mkdir()
            with self.assertRaisesRegex(ValueError, "retries"):
                targeted.first_attempt(archive, retry, "materiality", [])

    def test_prior_diagnostic_requires_replayed_scores_and_raw_study(self):
        name = "q8-1214-materiality-unit"
        with TemporaryDirectory() as tmp, patch.object(targeted, "inspect", return_value={"raw": "answer"}), \
                patch.object(targeted, "panel_inputs", return_value=({}, {}, {})), \
                patch.object(targeted, "cohort", return_value=({}, {})), patch.object(targeted, "score") as replay:
            archive = Path(tmp)
            folder = archive / "reports-1214" / name
            folder.mkdir(parents=True)
            selection = archive / targeted.REFERENCE / "panel"
            selection.mkdir(parents=True)
            save(selection / "selection.json", {"comparison": {"runs": {"install": "q8-install-1214-unit"}}})
            scores = {"passed": 3, "accounting": True, "outcomes": {c: {"execution": True} for c in targeted.FOUR}}
            replay.return_value = scores
            save(folder / "study.json", {"raw": "answer"})
            save(folder / "scores.json", scores)
            with self.assertRaises(FileNotFoundError):
                targeted.prepare(archive, None, trial="adjacent", previous=[name])
            save(folder / "grades.json", {"reviews": {}})
            targeted.prepare(archive, None, trial="adjacent", previous=[name])
            with self.assertRaisesRegex(ValueError, "not authorized"):
                targeted.prepare(archive, None, trial="control", previous=[name])
            replay.return_value = {**scores, "passed": 4}
            with self.assertRaisesRegex(ValueError, "evidence or grades"):
                targeted.prepare(archive, None, trial="control", previous=[name])
            save(folder / "scores.json", replay.return_value)
            targeted.prepare(archive, None, trial="control", previous=[name])
            save(folder / "study.json", {"raw": "altered"})
            with self.assertRaisesRegex(ValueError, "evidence or grades"):
                targeted.prepare(archive, None, trial="control", previous=[name])

    def test_never_skip_order_or_admit_a_changed_policy(self):
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            q.workload(None, {}, "twenty", [{"stage": "first"}])
        with patch.object(q, "plan", return_value=({"implementation": "changed"}, {}, {}, {})):
            with self.assertRaisesRegex(ValueError, "implementation changed"):
                q.workload(None, {"arm": "C", "implementation": "selected"}, "first", [])

    def test_pass_file_does_not_override_failure_or_replace_a_missing_grade(self):
        with TemporaryDirectory() as tmp, patch.object(q, "verify_selection"), \
                patch.object(q, "workload", return_value=({}, {}, {}, {})), \
                patch.object(q, "inspect", return_value={"raw": "answer"}), \
                patch.object(q, "score", return_value={"clean": False}):
            archive = Path(tmp)
            folder = archive / "reports-1214" / "test"
            folder.mkdir(parents=True)
            save(folder / "study.json", {"raw": "answer"})
            save(folder / "scores.json", {"clean": True})
            with self.assertRaises(FileNotFoundError):
                q.previous_stages(archive, {}, None, ["test"])
            save(folder / "grades.json", {"outcome": "missed"})
            with self.assertRaisesRegex(ValueError, "not clean"):
                q.previous_stages(archive, {}, None, ["test"])
            save(folder / "scores.json", {"clean": False})
            with self.assertRaisesRegex(ValueError, "not clean"):
                q.previous_stages(archive, {}, None, ["test"])

    def test_repeated_inputs_match_by_message_even_under_new_historical_labels(self):
        fields = {"model_sha256": "model", "request_sha256": "request", "upstream_ids_sha256": "ids",
                  "rendered_sha256": "text", "token_ids_sha256": "ids", "execution": True, "status": "complete",
                  "final_sha256": "same", "reasoning_sha256": "different"}

        def row(n, run):
            roles = ["facts", "explanation", "bindings"] + (["applications"] if n < 2 else [])
            return {"user_sha256": str(n), "roles": roles, "calls": {r: {
                **fields, "response_sha256": f"{run}:{n}:{r}", "raw_id": f"{run}:{n}:{r}"} for r in roles}}

        base = {f"old-{n}": row(n, "old") for n in range(4)}
        fresh = {f"new-{n}": row(n, "new") for n in reversed(range(4))}
        args = {"stage": "historical"}, fresh, {}, {"twenty": {"run": "old", "records": base}}
        self.assertEqual(len(q.repeat_comparison(*args)), 14)
        call = fresh["new-1"]["calls"]["facts"]
        call["token_ids_sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "tokenization"):
            q.repeat_comparison(*args)
        call.update(status="preflight_failure", response_sha256=None, final_sha256=None, execution=False)
        match = q.repeat_comparison(*args)["new-1.facts"]
        self.assertIsNone(match["same_final"])
        self.assertFalse(match["execution"])
