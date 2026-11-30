from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.premises import absolute_question, neutral_question, screen, unanchored_open_question, unresolved_reference


class PremiseScreen(unittest.TestCase):
    def test_cannot_skip_anchoring_an_assertion_in_caller_material(self):
        row = {"question": "Does the far side never receive sunlight?", "scope": [], "takeaway": None,
               "material": [{"status": "lead"}]}
        self.assertTrue(unanchored_open_question(row))
        self.assertFalse(unanchored_open_question({**row, "material": [{"status": "uncertain"}]}))
        self.assertFalse(unanchored_open_question({**row, "question": "Why does the far side never receive sunlight?"}))
    def test_refuted_why_question_can_be_offered_as_open_request(self):
        self.assertEqual(neutral_question("Why does the material never expand?"),
                         "Does the material never expand?")
        self.assertIsNone(neutral_question("Why should it work? Or does it?"))
        self.assertIsNone(neutral_question("What happens?"))

    def test_unresolved_referent_uses_the_objective_and_scope(self):
        row = {"question": "How does the device work?", "objective": "Explain its mechanism.",
               "scope": [], "material": [], "takeaway": None}
        self.assertIsNotNone(unresolved_reference(row))
        self.assertIsNone(unresolved_reference({**row, "objective": "Explain how a refrigerator moves heat."}))
        self.assertIsNone(unresolved_reference({**row, "scope": ["A household refrigerator"]}))
    def test_absolute_claim_cue_applies_to_why_presupposition_not_open_question(self):
        clause = "Why is the far side never lit?"
        self.assertEqual(absolute_question({"question": clause}), clause)
        self.assertIsNone(absolute_question({"question": "Is the far side ever lit?"}))
        self.assertIsNone(absolute_question({"question": "Why might the far side be lit?"}))

    def setUp(self):
        self.request = {"question": "Why is the far side never lit?"}
        self.probe = {"decision": "verify", "field": "question", "anchor": "far side never lit",
                      "premise": "The far side is never lit.", "searches": ["far side sunlight"]}
        self.evidence = "The far side of the Moon receives sunlight."
        self.ruling = {"status": "contradicted", "evidence_quote": self.evidence, "reason": self.evidence,
                       "proposed_question": "When does the far side receive sunlight?", "material_change": False}

    def run_screen(self, probe, ruling=None):
        def call(stage, *_):
            return probe if stage == "intake-screen" else ruling

        def broker(action, argument, _):
            if action == "document":
                return {"text": self.evidence, "page": argument, "sha256": "a" * 64}
            return {"pages": [{"url": "https://example.org/moon"}]}

        def windows(*_, **__):
            return [{"quote": self.evidence, "offset": 0}]

        with TemporaryDirectory() as place:
            return screen(Path(place), call, self.request, broker, windows)

    def test_presupposition_correction_requires_evidenced_quote(self):
        result = self.run_screen(self.probe, self.ruling)
        self.assertEqual(result[0], "premise_correction_required")
        with self.assertRaisesRegex(ValueError, "literal request span"):
            self.run_screen({**self.probe, "anchor": "different request"})
        unavailable = self.run_screen(self.probe, {**self.ruling, "evidence_quote": "made up"})
        self.assertEqual(unavailable[0], "premise_unresolved")

    def test_public_unknown_proceeds_and_private_gap_stops(self):
        self.assertIsNone(self.run_screen({"decision": "continue"}))
        self.assertEqual(self.run_screen({"decision": "clarify", "clarification": "How many replies?"}),
                         ("needs_input", "How many replies?"))
