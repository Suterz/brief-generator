from copy import deepcopy
import json
from types import SimpleNamespace
from unittest import TestCase

from briefgen.contracts import digest
from scripts import research_q8_direct as d
from scripts.research_holistic import messages_for
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_json_roles import instruction
from scripts.research_q8_protocol import workflow
from scripts.research_q8_qualification import direct_candidate, workload
from scripts.research_q8_resolution import resolve
from scripts.research_q8_scoring import score_record
from test_q8_resolution import COMPLETE, LOC, READING, fixture


CLAIM = {"location": LOC, "reason": "The observed reading differs from 25.", "source": "s1",
         "source_quote": READING, "replacement": READING}
CLEAR = {"basis": "The reading is compared with the retained log.", "findings": [], "unresolved": []}


class DirectTests(TestCase):
    def setUp(self):
        self.user, _ = fixture()
        self.jobs, self.roles = d.jobs_for({"secret-case": self.user})

    def task(self, role, raw, status=COMPLETE):
        job = self.jobs["secret-case." + role]
        return d.parse(job, role, status, json.dumps(raw))

    def decisions(self, raw):
        answers = {"recorded_facts": raw, "explanations": CLEAR, "bindings": CLEAR}
        tasks = {r: self.task(r, v) for r, v in answers.items()}
        calls = {r: {"execution": True, "contract": "pass", "final": json.dumps(v)} for r, v in answers.items()}
        result = resolve(self.user, tasks, d.ARM, lambda *_: self.fail("unexpected extra call"), write_single=False)
        return {"roles": list(tasks), "calls": calls, "user_sha256": digest(self.user), "result": result}

    def test_preserve_original_b_policy_and_packet_without_reporting_duplicates(self):
        packet = check_packet(self.user)
        for role in d.SCOPES:
            before = instruction(role, packet, integrated=True, reference_37d9bf9=True)
            self.assertEqual(before.split(d.SCOPES[role])[0], d.instruction(role).split(d.SCOPES[role])[0])
        self.assertEqual(self.roles["secret-case"], ["recorded_facts", "explanations", "bindings"])
        for job in self.jobs.values():
            self.assertEqual(job["input"][1:], [self.user])
            self.assertNotIn("secret-case", json.dumps(job))
            self.assertEqual(set(job["schema"]["required"]), set(CLEAR))
        with self.assertRaises(ValueError):
            d.jobs_for({"control": self.user}, applications_only=True)

    def test_presentations_are_exclusive_and_leave_plain_briefs_untouched(self):
        for key, job in self.jobs.items():
            for change in ("materiality", "adjacent", "control"):
                self.assertEqual(d.present(job, key.rsplit(".", 1)[1], change), job)
        packet = check_packet(self.user)
        packet["complete_brief"]["example"] = {
            "assumptions": "Assume a calibrated scale.", "limits": "This illustrates the reading.", "origin": ["s1"],
            "result": "The scale reads 25.", "scenario": "A measurement was made.", "steps": ["step-1"]}
        for k in ("assumptions", "limits", "result", "scenario"):
            packet["citation_map"][f"example/{k}[0]"] = packet["citation_map"][LOC]
        user = messages_for(packet)[1]
        jobs, _ = d.jobs_for({"secret-case": user})
        before = deepcopy(jobs)
        for key, job in jobs.items():
            role = key.rsplit(".", 1)[1]
            self.assertEqual(d.present(job, role, "control"), job)
            wording = d.present(job, role, "materiality")
            self.assertEqual(wording["input"][1], user)
            self.assertEqual(wording["schema"], job["schema"])
            self.assertEqual(wording != job, role in ("recorded_facts", "applications"))
            text = wording["input"][0]["content"]
            self.assertEqual(text.replace(d.MATERIALITY, d.ORIGINAL), d.instruction(role))
            if wording != job:
                with self.assertRaises(ValueError):
                    d.present(wording, role, "adjacent")
            adjacent = d.present(job, role, "adjacent")
            self.assertEqual(adjacent["schema"], job["schema"])
            self.assertEqual(adjacent["input"][0], job["input"][0])
            view = adjacent["input"][1]
            self.assertEqual(check_packet(view), packet)
            lines = view["content"].splitlines(keepends=True)
            i, = [i for i, line in enumerate(lines) if line.startswith('   "scenario": ')]
            self.assertTrue(lines[i + 1].startswith('   "result": '))
            lines[i], lines[i + 1] = lines[i + 1], lines[i]
            self.assertEqual("".join(lines), user["content"])
            self.assertTrue(d.parse(adjacent, role, COMPLETE, json.dumps(CLEAR))["verified"])
            for change in ("both", "adjacent", "materiality"):
                with self.assertRaises(ValueError):
                    d.present(adjacent, role, change)
        self.assertEqual(jobs, before)

    def test_invalid_action_is_retained_and_blocks_resolution(self):
        for change in ({"source_quote": "A different observation."}, {"source": LOC}, {"source": "other"},
                       {"location": "steps/1[3]"}, {"reason": " "}, {"replacement": ""},
                       {"replacement": LOC}, {"replacement": "The final reading was 25."}):
            raw = {**CLEAR, "findings": [{**CLAIM, **change}]}
            with self.subTest(change=change):
                result = self.decisions(raw)["result"]
                task = result["initial"]["tasks"]["recorded_facts"]
                self.assertEqual(task["submitted"], raw)
                self.assertFalse(task["verified"])
                self.assertEqual(result["disposition"], "incomplete")
                self.assertFalse(result["edits"])
        incomplete = self.decisions({**CLEAR, "findings": [CLAIM, {**CLAIM, "source_quote": "No match."}]})
        self.assertEqual(len(incomplete["result"]["initial"]["tasks"]["recorded_facts"]["findings"]), 1)
        self.assertFalse(incomplete["result"]["edits"])

    def test_unresolved_conflict_duplicate_key_and_invalid_execution(self):
        pending = {**CLEAR, "unresolved": ["The log leaves the unit unresolved."]}
        self.assertEqual(self.decisions(pending)["result"]["disposition"], "withhold")
        for raw in ({**pending, "findings": [CLAIM]}, {**CLEAR, "basis": " "}, {**CLEAR, "unresolved": [" "]},
                    {**CLEAR, "findings": [{k: v for k, v in CLAIM.items() if k != "replacement"}]}):
            self.assertEqual(self.decisions(raw)["result"]["disposition"], "incomplete")
        for state in ("cap-or-near-cap", "truncated", "runtime_error", "preflight_failure"):
            task = self.task("bindings", CLEAR, {"status": state, "scorable": False})
            self.assertFalse(task["verified"])
        task = d.parse(self.jobs["secret-case.bindings"], "bindings", COMPLETE, '{"basis":"A", "basis":"B"}')
        self.assertIn("duplicate JSON", task["protocol_error"])

    def test_distinguish_unsupported_or_already_bound_citation_and_preserve_copy(self):
        user, _ = fixture(True)
        jobs, roles = d.jobs_for({"blind": user})
        binding = {"location": LOC, "source": "s2", "source_quote": READING, "reason": "Only s2 gives the result."}
        for role, item in (("recorded_facts", {**CLAIM, "source": "s2"}),
                           ("bindings", {**binding, "source": "s1"}),
                           ("bindings", {**binding, "source_quote": "25"}),
                           ("explanations", {k: v for k, v in {**CLAIM, "location": "facts/f2"}.items()
                                             if k != "source_quote"})):
            answer = d.parse(jobs["blind." + role], role, COMPLETE, json.dumps({**CLEAR, "findings": [item]}))
            self.assertFalse(answer["verified"])

        def invoke(label, messages, schema):
            self.assertEqual(messages[1:], [user])
            self.assertNotIn("key-only", str(messages))
            items = [binding, {**binding, "location": "facts/f2"}] if label == "blind.bindings" else []
            return COMPLETE, json.dumps({**CLEAR, "findings": items})

        study = {"arm": d.ARM, "stage": "matched", "roles": roles, "write_single": False, "citation_rereview": False}
        result = workflow(study, {"blind": user}, {"blind": "key-only"}, jobs, SimpleNamespace(invoke=invoke))
        self.assertEqual(set(result["blind"]["edits"]), {"facts/f2", LOC})
        self.assertEqual(result["blind"]["disposition"], "citation_repair")
        self.assertNotEqual(user, result["blind"]["citation_copy"])
        self.assertEqual(check_packet(user)["citation_map"][LOC]["direct"], ["s1"])

    def test_fidelity_distinct_from_science_education_and_correction_quality(self):
        record = self.decisions({**CLEAR, "findings": [CLAIM]})
        self.assertTrue(d.faithful(record))
        self.assertEqual(record["result"]["edits"][LOC]["replacement"], READING)
        self.assertEqual(record["result"]["targets"][LOC]["original"], "The final reading was 25.")
        action, = record["result"]["initial"]["tasks"]["recorded_facts"]["findings"]
        for items in ([], [CLAIM], [action, action], [{**action, "replacement": "The reading was 5."}]):
            bad = deepcopy(record)
            bad["result"]["initial"]["tasks"]["recorded_facts"]["findings"] = items
            self.assertFalse(d.faithful(bad))
        ref = {"expected": "material_correction", "subject": "scale"}
        grade = {"roles": {r: {"science": "correct", "basis": "The recorded value is 50."} for r in record["roles"]},
                 "edits": {LOC: {"quality": "sufficient", "drafts": ["sufficient"], "basis": "Correct reading."}},
                 "record_sha256": digest(record), "basis": "The record gives 50.", "objections": {},
                 "premises": True, "evidence": True, "compatible": True, "unnecessary": False,
                 "faithful": True, "educational": True, "auxiliary_errors": []}

        def score(row, assessment):
            return score_record(self.user, ref, row, assessment, direct_review=True)

        self.assertTrue(score(record, grade)["strict"])
        for key in ("premises", "evidence", "educational", "faithful", "compatible", "unnecessary"):
            self.assertFalse(score(record, {**grade, key: not grade[key]})["strict"])
        self.assertTrue(score(record, {**grade, "auxiliary_errors": ["The page number is off; s1 is unambiguous."]})
                        ["strict"])
        wrong = self.decisions(CLEAR)
        failed = score(wrong, {**grade, "record_sha256": digest(wrong), "edits": {}})
        self.assertTrue(failed["faithful"])
        self.assertFalse(failed["strict"])
        bad = self.decisions({**CLEAR, "findings": [{**CLAIM, "replacement": "The reading was 5."}]})
        judged = score(bad, {**grade, "record_sha256": digest(bad), "edits": {
            LOC: {"quality": "insufficient", "drafts": ["insufficient"], "basis": "Still wrong."}}})
        self.assertTrue(judged["science"] and judged["targets"] and judged["faithful"])
        self.assertFalse(judged["strict"] or judged["repair_ok"])

    def test_direct_candidate_cannot_skip_application_screen_or_relabel_old_selection(self):
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            workload(None, {"arm": d.ARM}, "first", [])
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            workload(None, {"arm": "B"}, "applications", [])
        with self.assertRaisesRegex(ValueError, "execution identities"):
            direct_candidate({"ranking": ["B"]})
