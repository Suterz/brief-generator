from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.premises import screen


class PremiseScreen(unittest.TestCase):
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
