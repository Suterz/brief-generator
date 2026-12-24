from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest
from scripts.research_holistic import messages_for
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_plain_audit import FIDELITY
from scripts.research_q8_resolution import citation_copy, resolve
from scripts.research_q8_scoring import citation_delta, evaluate, required, score_record, submitted_drafts, unused_drafts
from test_q8_plain import GROUNDED
from test_q8_resolution import COMPLETE, LOC, READING, fixture


def sample(kind="material_correction", draft=READING, writer=False, partial=False):
    user, tasks = fixture(kind == "citation_repair")
    if kind == "material_correction":
        tasks["explanations"]["findings"][0]["replacement"] = draft
    if kind == "accept":
        tasks["explanations"]["findings"] = []
    if partial:
        tasks["bindings"]["findings"].pop()
    ref = {"expected": kind, "subject": "test", "category": "citation" if kind == "citation_repair" else "fact"}
    calls = {role: {"execution": True, "contract": "unconstrained"} for role in tasks}

    def submit(label, *_):
        calls[label] = {"execution": True, "contract": "pass"}
        return COMPLETE, json.dumps({"action": "edit", "replacement": READING, "justification": "The log."})

    result = resolve(user, tasks, "A", submit, write_single=writer)
    if kind == "citation_repair":
        result["citation_copy"] = citation_copy(user, result)
    record = {"user_sha256": digest(user), "calls": calls, "result": result, "roles": list(tasks)}
    grade = {"record_sha256": digest(record), "premises": True, "compatible": True, "unnecessary": False,
             "evidence": True, "basis": "Compare the final reading to the supplied log.", "objections": {},
             "roles": {role: {"science": "correct", "basis": "One observed reading."} for role in tasks},
             "edits": {loc: {"basis": "Matches the log.", "quality": "sufficient",
                             "drafts": ["sufficient" for _ in group["replacement_options"]]}
                       for loc, group in result["targets"].items()}}
    return user, ref, record, grade


class IndependentScores(TestCase):
    def test_expected_targets_cover_all_assertions_and_exclude_incidental_propagation(self):
        def topic(n):
            return set(required({"expected": "material_correction", "topic": n}))
        self.assertEqual(required({"expected": "material_correction", "subject": "shadow-comparison"}),
                         {"example/result[0]": []})
        self.assertEqual(topic("02"), {"steps/2[0]", "steps/2[1]"})
        self.assertEqual(topic("05"), {"facts/f4", "steps/2[0]", "conclusion[2]"})
        self.assertEqual(topic("16"), {LOC})
        self.assertEqual(required({"expected": "citation_repair", "topic": "28"}),
                         {"facts/f4": ["d5-4-58"], "steps/1[1]": ["d5-4-58"]})
        self.assertEqual(required({"expected": "accept", "topic": "15"}), {})
        self.assertEqual(required({"expected": "material_correction", "subject": "classroom-pendulums"}),
                         {"example/result[0]": []})

    def test_independent_grades_cannot_be_reused_after_a_response_change(self):
        for kind in ("accept", "material_correction", "citation_repair"):
            args = sample(kind)
            self.assertTrue(score_record(*args)["strict"])
            for key in ("evidence", "compatible", "unnecessary", "premises"):
                grade = args[-1]
                changed = score_record(*args[:-1], {**grade, key: not grade[key]})
                self.assertFalse(changed["strict"])
                self.assertTrue(changed["matched"])
            args[2]["calls"]["bindings"]["response_sha256"] = "other"
            with self.assertRaisesRegex(ValueError, "changed record"):
                score_record(*args)

    def test_editorial_text_loses_credit_even_when_the_proposed_disposition_is_correct(self):
        user, ref, record, grade = sample(draft="Specify a reading of 50.")
        grade["edits"][LOC]["drafts"] = ["editorial"]
        with self.assertRaisesRegex(ValueError, "inconsistent credit"):
            score_record(user, ref, record, grade)
        grade["edits"][LOC]["quality"] = "editorial"
        scores = score_record(user, ref, record, grade)
        self.assertTrue(scores["science"] and scores["verified"] and scores["targets"])
        self.assertFalse(scores["strict"] or scores["repair_ok"])
        user, ref, record, grade = sample(draft="Specify a reading of 50.", writer=True)
        grade["edits"][LOC]["drafts"] = ["editorial"]
        scores = score_record(user, ref, record, grade)
        self.assertTrue(scores["strict"])
        self.assertEqual(scores["edits"][LOC]["drafts"], ["editorial"])
        record["calls"]["repair-01"]["execution"] = False
        self.assertFalse(score_record(user, ref, record, {**grade, "record_sha256": digest(record)})["strict"])

    def test_conflicting_clear_preserves_both_drafts_without_correcting_the_missing_decision(self):
        user, ref, record, grade = sample()
        self.assertEqual(len(submitted_drafts(record)), 1)
        self.assertEqual(unused_drafts(record), [])
        tasks = record["result"]["initial"]["tasks"]
        tasks["recorded_facts"].update(verified=False, protocol_error="CLEAR conflicts with a factual correction")
        record["calls"]["recorded_facts"]["final"] = (
            f"CONTRADICTED|{LOC}|s1|{READING}|Incorrect number.|{READING}\nCLEAR|The source is correct.")
        record["result"] = resolve(user, tasks, "A", lambda *_: self.fail("no writer"), write_single=True)
        drafts = record["unused_drafts"] = unused_drafts(record)
        self.assertEqual(drafts, [{"location": LOC, "role": role, "text": READING}
                                  for role in ("recorded_facts", "explanations")])
        grade.update(edits={}, record_sha256=digest(record))
        with self.assertRaisesRegex(ValueError, "each unused draft"):
            score_record(user, ref, record, grade)
        grade["unused_drafts"] = [{"draft_sha256": digest(d), "quality": "sufficient", "basis": "The log says 50."}
                                  for d in drafts]
        outcome = score_record(user, ref, record, grade)
        self.assertEqual(outcome["actual"], "incomplete")
        self.assertFalse(outcome["repair_ok"] or outcome["strict"])
        self.assertEqual([d["quality"] for d in outcome["unused_drafts"]], ["sufficient"] * 2)
        grade["unused_drafts"].reverse()
        with self.assertRaisesRegex(ValueError, "recorded order"):
            score_record(user, ref, record, grade)

    def test_wrong_json_location_and_delimiter_material_proposal_keep_the_submitted_target(self):
        _, _, record, _ = sample()
        task = record["result"]["initial"]["tasks"]["explanations"]
        task.update(verified=False, findings=[])
        wrong = {"location": "facts/f1", "replacement": READING}
        for value in (json.dumps({"findings": [wrong]}), f"MATERIAL|facts/f1|s1|Reason.|{READING}"):
            record["calls"]["explanations"]["final"] = value
            self.assertEqual(unused_drafts(record), [{"role": "explanations", "location": "facts/f1", "text": READING}])
        for malformed in ('{"findings": [', '{"findings": [null]}', "MATERIAL|facts/f1|s1|Reason."):
            record["calls"]["explanations"]["final"] = malformed
            self.assertEqual(unused_drafts(record), [])

    def test_extractor_cannot_erase_a_draft_from_the_sealed_scientific_inventory(self):
        _, _, record, _ = sample()
        record["inventory"] = {role: {"observations": []} for role in record["roles"]}
        record["inventory"]["explanations"]["observations"].append(
            {"kind": "material", "location": LOC, "replacements": [READING, "Specify 50."]})
        self.assertEqual(unused_drafts(record), [{"location": LOC, "role": "explanations", "text": "Specify 50."}])
        record["result"]["targets"].clear()
        self.assertEqual([d["text"] for d in unused_drafts(record)], [READING, "Specify 50."])

    def test_copy_must_be_exact_and_kept_finding_must_cover_each_separate_claim(self):
        user, ref, record, grade = sample("citation_repair", partial=True)
        scores = score_record(user, ref, record, grade)
        self.assertTrue(scores["citation_copy"])
        self.assertFalse(scores["targets"] or scores["strict"])
        amended = check_packet(record["result"]["citation_copy"])
        for change in ("extra", "text", "excerpt"):
            copy = deepcopy(amended)
            if change == "extra":
                copy["citation_map"]["facts/f1"]["direct"].append("s2")
            elif change == "text":
                copy["complete_brief"]["facts"][0]["proposition"] = "Most readings were 50."
            else:
                copy["retained_excerpts"][0]["quote"] += " Additional record."
            self.assertFalse(citation_delta(user, ref, messages_for(copy)[1]))

    def test_faithful_wrong_review_and_unfaithful_correct_review_both_fail(self):
        user, ref, record, grade = sample("accept")
        record["calls"]["extract"] = {"response_sha256": "response", "execution": True, "contract": "pass"}
        record["inventory"] = {r: {**GROUNDED, "science": "correct", "observations": [{"kind": "clear"}]}
                               for r in record["roles"]}
        record["result"]["extraction"] = {"transcript": [{"role": r, "kind": "clear"} for r in record["roles"]]}
        grade["record_sha256"] = digest(record)
        grade["extraction"] = {**{k: True for k in FIDELITY}, "response_sha256": "response",
                               "basis": "Three clearances.", "faithful": True}
        self.assertTrue(score_record(user, ref, record, grade)["strict"])
        altered = deepcopy(record)
        altered["inventory"]["explanations"]["premises"] = False
        changed = score_record(user, ref, altered, {**grade, "record_sha256": digest(altered)})
        self.assertTrue(changed["science"] and changed["extraction"]["complete"])
        self.assertFalse(changed["grounded"] or changed["strict"])
        grade["extraction"].update(references=False, faithful=False)
        self.assertFalse(score_record(user, ref, record, grade)["strict"])
        grade["extraction"].update(references=True, faithful=True)
        grade["roles"]["explanations"]["science"] = "incorrect"
        with self.assertRaisesRegex(ValueError, "changed after extraction"):
            score_record(user, ref, record, grade)
        record["inventory"]["explanations"]["science"] = "incorrect"
        grade["record_sha256"] = digest(record)
        outcome = score_record(user, ref, record, grade)
        self.assertFalse(outcome["strict"])
        self.assertTrue(outcome["extraction"]["faithful"])

    @patch.dict("scripts.research_q8_scoring.COUNTS", {"test": (0, 0, 1, 3)})
    def test_original_citation_decision_and_independent_rereview_are_both_required(self):
        user, ref, record, grade = sample("citation_repair")
        _, _, rerun, second = sample("accept")
        users, key = {"a": user}, {"a": ref}
        record["result"]["bundle"] = {"fixture": True}
        grade["record_sha256"] = digest(record)
        rerun["user_sha256"] = digest(record["result"]["citation_copy"])
        second["record_sha256"] = digest(rerun)
        config = {"suite": "test", "messages_sha256": digest(users), "key_sha256": digest(key),
                  "case_order": ["a"], "citation_rereview": True}
        study = {"run": "unit", "records": {"a": record}, "config": config}
        grades = {"grader": "reader", "study_sha256": digest(study), "reviews": {"a": grade}}
        self.assertFalse(evaluate(study, users, key, grades)["clean"])
        study["records"]["citation-a"] = rerun
        grades["reviews"]["citation-a"] = second
        with self.assertRaisesRegex(ValueError, "exact study"):
            evaluate(study, users, key, grades)
        grades["study_sha256"] = digest(study)
        self.assertTrue(evaluate(study, users, key, grades)["clean"])
        second["roles"]["bindings"]["science"] = "incorrect"
        result = evaluate(study, users, key, grades)
        self.assertFalse(result["clean"])
        self.assertEqual(result["outcomes"]["a"]["actual"], "citation_repair")
