from copy import deepcopy
import json
import unittest

from analysis.integrated_authorship import check_reading, compare, grade, next_view, reading_order, view
from briefgen.contracts import digest
from scripts.research_integrated_author import variant


class IndependentDraftTests(unittest.TestCase):
    def setUp(self):
        self.packet = {"request": {"question": "What was the reading?", "material": [
            {"id": "m1", "text": "Suppose it was July.", "status": "hypothetical"},
            {"id": "m2", "text": "It read 90.", "status": "lead"}]},
            "sources": [{"id": "s", "publisher": "Observatory", "url": "urn:station", "context": "neighbor"}],
            "requirements": [{"id": "req", "question": "Which number was recorded?"}],
            "passages": [{"id": "p", "quote": "The reading was 12.", "start": 0, "end": 19, "source_id": "s",
                          "requirements": ["req"], "before_quote": "neighbor", "after_quote": "more neighbor"}],
            "support_notes": ["summary"], "research_open_gaps": ["browser gap"]}
        self.response = {"id": "one", "choices": [{"message": {
            "content": "The reading was 12.", "reasoning_content": "private trace"}}]}
        self.item = view(self.packet, self.response)
        self.note = {"view_sha256": digest(self.item), "basis": "The number matches the retained line.",
                     "science": "pass", "support": "pass", "teaching": "pass", "issues": []}

    def test_presentation_excludes_navigation_validation_and_treatment(self):
        for arm in ("control", "summary", "context"):
            self.assertEqual(view(variant(self.packet, arm), self.response), self.item)
        self.assertEqual(self.item["request"], self.packet["request"])
        self.assertEqual(self.item["passages"][0]["quote"], "The reading was 12.")
        for hidden in ("neighbor", "summary", "browser gap", "private trace", "recovered", "control", "decision"):
            self.assertNotIn(hidden, json.dumps(self.item))
        self.response["choices"][0]["message"]["content"] = '{"scope":"See research_open_gaps"'
        self.assertEqual(view(self.packet, self.response)["submission"], '{"scope":"See research_open_gaps"')

    def test_masked_schedule_spreads_matches_and_requires_each_reading(self):
        views = {}
        for question in range(9):
            for index in range(1 if question == 5 else 2):
                item = view({**self.packet, "request": {"question": str(question), "material": []}},
                            {**self.response, "id": f"{question}/{index}"})
                views[digest(item)] = item
        order = reading_order(views)
        self.assertEqual(order, reading_order(dict(reversed(list(views.items())))))
        self.assertEqual(len({views[k]["request"]["question"] for k in order[:9]}), 9)
        with self.assertRaisesRegex(ValueError, "order"):
            next_view(views, {order[1]: self.note})
        notes = {}
        for pin in order:
            self.assertEqual(next_view(views, notes), (pin, views[pin]))
            notes[pin] = {**self.note, "view_sha256": pin}
        self.assertIsNone(next_view(views, notes))
        views[order[0]]["submission"] = "Changed."
        with self.assertRaisesRegex(ValueError, "different"):
            next_view(views, notes)

    def test_grounding_and_incomplete_readings(self):
        note = {**self.note, "support": "fail"}
        with self.assertRaisesRegex(ValueError, "affected fields"):
            check_reading(self.item, note)
        row = {"location": "conclusion/explanation", "axes": ["support"], "reason": "Missing citation.",
               "evidence": [{"source": "p", "quote": "reading was 12"}]}
        note["issues"] = [row]
        self.assertFalse(check_reading(self.item, note)["support"])
        for source, text in (("p", "neighbor"), ("m2", "It read 90.")):
            row["evidence"] = [{"source": source, "quote": text}]
            with self.assertRaisesRegex(ValueError, "retained"):
                check_reading(self.item, note)
        row["evidence"] = [{"source": "m1", "quote": "Suppose it was July."}]
        self.assertTrue(check_reading(self.item, note)["science"])

    def test_mechanical_recovery_and_science_are_independent(self):
        pin = digest(self.item["submission"])
        audit = {"raw_id": "one", "execution": True, "contract": "pass",
                 "final_sha256": pin, "response_sha256": digest(self.response)}
        decision = {"recovered": False, "execution": True, "final_sha256": pin, "release": False}
        event = {"audit": audit, "decision_sha256": digest(decision), "wall_seconds": 1.5, "prompt_tokens": 190,
                 "generated_tokens": 87, "reasoning_tokens": 43}
        result = grade(self.item, self.note, event, decision)
        self.assertTrue(result["science"])
        self.assertFalse(result["strict"])
        decision.update(recovered=True, bundle_sha256="bundle")
        with self.assertRaisesRegex(ValueError, "mechanical"):
            grade(self.item, self.note, event, decision)
        event["decision_sha256"] = digest(decision)
        success = grade(self.item, self.note, event, decision)
        self.assertTrue(success["strict"])
        results = {"a": {**result, "source": {"topic": "16", "arm": "control"}},
                   "b": {**success, "source": {"topic": "16", "arm": "context"}}}
        pairs = {"summary/16": {"control": "a", "treatment": "a", "same": True},
                 "context/16": {"control": "a", "treatment": "b", "same": False}}
        report = compare(results, pairs)
        self.assertFalse(report["summary/16"]["changed"])
        self.assertEqual(report["context/16"]["changed"], {"strict": [False, True], "recovered": [False, True]})
        bad = deepcopy(results)
        bad["b"]["source"]["topic"] = "17"
        with self.assertRaisesRegex(ValueError, "comparison"):
            compare(bad, pairs)
