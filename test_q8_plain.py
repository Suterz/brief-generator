import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read
from scripts.research_benchmark import make_bundle
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_q8_plain import (
    check_observations, extraction_job, mentioned, passages, plain_plan, transcribe,
)
from scripts.research_q8_plain_screen import check_inventory, collect_inventory, publish
from scripts.research_task_architecture import SCOPES, joined


RESULT = "example/result[0]"
TARGET = "The post is three meters tall even under another sunlight angle."
WITNESS = "Compare at one angle on level ground."
F_EDIT = "With equal angles on level ground, the height works out to three meters."
A_EDIT = "The shadow ratio yields three meters if the angles match on level ground."
GROUNDED = {"evidence": True, "premises": True, "compatible": True, "unnecessary": False}


def packet():
    return {
        "complete_brief": {
            "facts": [], "introduction": {"explanation": "Compare lengths.", "fact_ids": []},
            "conclusion": {"explanation": "Scope matters.", "fact_ids": []},
            "example": {"scenario": "Two shadows.", "assumptions": "Use this model.", "result": TARGET,
                        "limits": "An example."}, "transfer": None,
        },
        "retained_excerpts": [{"id": "s1", "quote": WITNESS}, {"id": "s2", "quote": "Another claim."}],
        "checked_calculations": {},
        "citation_map": {k: {"direct": ["s1"]} for k in (
            "introduction[0]", "conclusion[0]", "example/scenario[0]", "example/assumptions[0]", RESULT,
            "example/limits[0]")},
    }


def transcript(finals, *obs):
    return transcribe(json.dumps({"observations": list(obs)}), finals)


class PlainReviewTests(TestCase):
    def setUp(self):
        self.final = {"recorded_facts": f"{RESULT} conflicts with s1: {WITNESS}\nUse: {F_EDIT}",
                      "explanations": "That example is outside my scope. No inference edits.",
                      "applications": f"{RESULT} says: {TARGET}\n\nAngles are open in s1. Replace with {A_EDIT}",
                      "bindings": "s1 is already attached. No binding issue."}
        self.observations = [
            {"kind": "material", "passages": ["F01", "F02"], "location": RESULT, "source": "s1",
             "source_quote": WITNESS, "replacements": [F_EDIT]},
            {"kind": "clear", "passages": ["E01"]},
            {"kind": "material", "passages": ["A01", "A02"], "location": RESULT, "replacements": [A_EDIT]},
            {"kind": "clear", "passages": ["B01"]},
        ]

    def test_same_packet_and_original_policy_no_reporting_syntax_or_labels(self):
        data = packet()
        message = {"role": "user", "content": json.dumps(data)}
        jobs, assignment = plain_plan({"hidden-label": message})
        self.assertEqual(tuple(assignment["hidden-label"]), tuple(SCOPES))
        for role in SCOPES:
            job = jobs[f"hidden-label.{role}"]
            self.assertEqual(set(job), {"input"})
            system, user = job["input"]
            self.assertEqual(user, message)
            self.assertIn(SCOPES[role], system["content"])
            self.assertIn("learning objective", system["content"])
            for forbidden in ("hidden-label", "CHECK", "CLEAR", "RESULT|", "JSON", "schema", "extractor"):
                self.assertNotIn(forbidden, system["content"])

    def test_extraction_only_sees_finals_and_order_preserves_passage_ids(self):
        job = extraction_job(self.final)
        reversed_job = extraction_job(dict(reversed(self.final.items())))
        self.assertEqual(job["schema"], reversed_job["schema"])
        forward = json.loads(job["input"][1]["content"])
        self.assertEqual(forward[::-1], json.loads(reversed_job["input"][1]["content"]))
        self.assertNotIn("complete_brief", str(job))
        self.assertNotIn("reasoning_content", str(job))
        for review in forward:
            self.assertEqual("".join(review["passages"].values()), self.final[review["role"]])
        with self.assertRaisesRegex(ValueError, "isolated"):
            extraction_job({"applications": "private</think>final"})

    def test_separate_proposals_survive_in_both_orders(self):
        for finals in (self.final, dict(reversed(self.final.items()))):
            rows = transcript(finals, *self.observations)
            tasks = check_observations(rows, packet(), finals)
            self.assertEqual(joined(tasks)["disposition"], "material_correction")
            self.assertEqual(tasks["recorded_facts"]["findings"][0]["replacement_options"], [F_EDIT])
            self.assertEqual(tasks["applications"]["findings"][0]["replacement_options"], [A_EDIT])
            self.assertEqual(tasks["applications"]["observations"][0]["references"]["evidence"], ["s1"])
            self.assertEqual(tasks["applications"]["observations"][0]["text"], finals["applications"])

    def test_one_objection_survives_three_independent_clearances(self):
        self.final["recorded_facts"] = "No factual issue."
        self.observations[0] = {"kind": "clear", "passages": ["F01"]}
        rows = transcript(self.final, *self.observations)
        tasks = check_observations(rows, packet(), self.final)
        self.assertEqual(joined(tasks)["disposition"], "material_correction")

    def test_no_mixed_roles_invented_actions_or_silent_dropped_passages(self):
        for changed in ({"passages": ["A01", "F02"]}, {"passages": ["F01"], "replacements": []},
                        {"source": "s11"}, {"source_quote": "Not in the final."},
                        {"location": "example/limits[0]"}, {"replacements": [A_EDIT]}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                transcript(self.final, {**self.observations[0], **changed}, *self.observations[1:])
        self.assertFalse(mentioned("s1", "s10 s1-2 s1/3"))
        self.assertFalse(mentioned("facts/f1", "facts/f12"))

    def test_erroneous_science_can_be_faithfully_extracted_then_fail_validation(self):
        self.final["recorded_facts"] = self.final["recorded_facts"].replace("s1", "s2")
        self.observations[0]["source"] = "s2"
        rows = transcript(self.final, *self.observations)
        with self.assertRaisesRegex(ValueError, "source witness"):
            check_observations(rows, packet(), self.final)
        self.final["recorded_facts"] = "The record has no issue."
        self.observations[0] = {"kind": "clear", "passages": ["F01"]}
        self.final["applications"] = self.final["applications"].replace(TARGET, "Something else.")
        rows = transcript(self.final, *self.observations)
        with self.assertRaisesRegex(ValueError, "exact target"):
            check_observations(rows, packet(), self.final)

    def test_silence_is_incomplete_and_question_is_unresolved(self):
        for kind, expected in (("context", "incomplete"), ("unclear", "incomplete"), ("unresolved", "withhold")):
            self.observations[1]["kind"] = kind
            rows = transcript(self.final, *self.observations)
            self.assertEqual(joined(check_observations(rows, packet(), self.final))["disposition"], expected)

    def test_only_a_retained_unbound_witness_can_propose_citation(self):
        data = ("local-transit", "citation", "When does service end?", "The card lists the stops.",
                "The last service departs at dusk.", "The last service departs at dusk.", "Only timetable supplies time.")
        with TemporaryDirectory() as tmp:
            source = whole_packet(make_bundle(Path(tmp) / "test", data, False))
        finals = {"bindings": "facts/f2 needs s2: The last service departs at dusk."}
        row = {"kind": "citation", "location": "facts/f2", "source": "s2", "passages": ["B01"],
               "source_quote": data[4]}
        result = check_observations(transcript(finals, row), source, finals)
        self.assertEqual(joined(result)["disposition"], "citation_repair")
        source["citation_map"]["facts/f2"]["direct"].append("s2")
        with self.assertRaisesRegex(ValueError, "invalid citation"):
            check_observations(transcript(finals, row), source, finals)
        jobs, _ = plain_plan({"sealed-key": messages_for(source)[1]})
        self.assertNotIn("sealed-key.applications", jobs)

    def test_independent_inventory_cannot_change_review_or_skip_a_passage(self):
        data = {"records": {"review": {"passages": passages("applications", "first\nlast"), "scorable": True,
                                       "final_sha256": digest("first\nlast")}}}
        obs = {"kind": "clear", "basis": "Explicit role judgment", "passages": ["A01", "A02"]}
        grade = {**GROUNDED, "science": "incorrect", "basis": "Misses the contradiction.", "repair": "missing",
                 "observations": [obs]}
        receipt = {"science_sha256": digest(data), "grader": "reader", "reviews": {"review": grade}}
        check_inventory(data, receipt)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "panel"
            folder.mkdir()
            def ready(inputs, *_):
                self.assertEqual(read(folder / "science.json"), data)
                publish(folder, receipt)
                return inputs, [], []
            with patch("scripts.research_q8_plain_screen.select.select", side_effect=ready):
                self.assertEqual(collect_inventory(folder, data), digest(receipt))
            self.assertFalse((folder / "graded.fifo").exists())
            with self.assertRaises(FileExistsError):
                publish(folder, receipt)
        obs["passages"].pop()
        with self.assertRaisesRegex(ValueError, "exact scientific final"):
            check_inventory(data, receipt)
        data["records"]["review"]["scorable"] = False
        with self.assertRaisesRegex(ValueError, "bound to another"):
            check_inventory(data, receipt)

    def test_inventory_preserves_even_incorrect_science_but_cannot_invent_a_location_quote_or_draft(self):
        text = self.final["recorded_facts"]
        data = {"records": {"review": {"passages": passages("recorded_facts", text), "scorable": True,
                                       "final_sha256": digest(text)}}}
        obs = {**self.observations[0], "basis": "Contradiction with s1."}
        grade = {**GROUNDED, "science": "incorrect", "compatible": False, "basis": "Incompatible alternative.",
                 "repair": "sufficient", "observations": [obs]}
        receipt = {"science_sha256": digest(data), "grader": "reader", "reviews": {"review": grade}}
        check_inventory(data, receipt)
        for change in ({"location": "conclusion[0]"}, {"source": "s2"}, {"source_quote": "Missing words."},
                       {"replacements": []}, {"replacements": [A_EDIT]}, {"passages": ["F01", "F01", "F02"]}):
            grade["observations"] = [{**obs, **change}]
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_inventory(data, receipt)
        grade["observations"] = [obs]
        del grade["compatible"]
        with self.assertRaisesRegex(ValueError, "grounding"):
            check_inventory(data, receipt)
