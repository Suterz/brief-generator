from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from briefgen.contracts import TEXT, reject_echoed_transfer, save, stated_percentages, validate
from briefgen.runtime import generation_schema
from briefgen.workflow import Stop, bound_content_schema, candidate_passages, confirm_live, missing_decision


class ResearchControls(unittest.TestCase):
    def test_scoped_reported_arithmetic_is_checked_exactly(self):
        good, bad = stated_percentages("(48 kWh / 60 kWh) * 100 = 80%; 75/100 = 95%")
        self.assertEqual(good["calculated_percent"], "80")
        self.assertTrue(good["valid"])
        self.assertFalse(bad["valid"])
    def test_model_can_only_cite_real_evidence_or_a_calculation_slot(self):
        packet = {"passages": [{"id": "passage-seven"}], "requirements": [{"id": "objective"}],
                  "request": {"material": [{"id": "given", "status": "approved"},
                                           {"id": "unverified", "status": "lead"}]}}
        props = bound_content_schema(packet)["properties"]
        fact = props["facts"]["items"]["properties"]
        self.assertIn("given", fact["evidence_ids"]["items"]["enum"])
        self.assertNotIn("unverified", fact["evidence_ids"]["items"]["enum"])
        self.assertIn("calc-1", fact["evidence_ids"]["items"]["enum"])
        self.assertNotIn("enum", props["transfer"]["properties"]["fact_ids"]["items"])

    def test_transfer_cannot_simply_repeat_the_opening_question(self):
        with self.assertRaisesRegex(ValueError, "repeats"):
            reject_echoed_transfer("Why is the shadow soft?", "Why is the shadow soft?")
        reject_echoed_transfer("Why is the shadow soft?", "What changes if only the center of the lamp shines?")

    def test_vague_request_requires_caller_but_public_unknown_does_not(self):
        self.assertIsNotNone(missing_decision({"audience": "Everyone", "prior": "unknown",
                                               "objective": "Learn about batteries"}))
        self.assertIsNone(missing_decision({"audience": "Photographers", "prior": "See shadows",
                                           "objective": "Explain why the shadow edge softens"}))

    def test_generation_compatibility_preserves_full_validation(self):
        self.assertNotIn("pattern", generation_schema(TEXT))
        with self.assertRaises(ValueError):
            validate(TEXT, "   ")

    def test_passage_candidates_keep_original_offsets_and_conditions(self):
        text = ("Index of experiments.\n\nThe comparison uses the same inlet pressure "
                "before and after the valve changes. No other setting changes.\n\nCopyright notice.")
        assignment = {"searches": ["inlet pressure", "valve comparison"],
                      "requirements": [{"question": "Which conditions were held fixed?"}]}
        best = candidate_passages(text, assignment)[0]
        self.assertIn("same inlet pressure", best["quote"])
        self.assertEqual(best["quote"], text[best["offset"]:best["offset"] + len(best["quote"])])

    def test_warm_cache_requires_live_search_and_document(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            cache = out / "retrieval"
            cache.mkdir()
            save(cache / "r1-01.json", {"action": "wikimedia", "input": "public question",
                                       "result": {"pages": [], "requests": 1}})
            save(cache / "r1-02.json", {"action": "document", "input": "https://example.org",
                                       "result": {"text": "previously retrieved", "requests": 1}})
            with patch("briefgen.workflow.broker", return_value={"error": "offline", "requests": 0}):
                with self.assertRaisesRegex(Stop, "live search"):
                    confirm_live(out)
            with patch("briefgen.workflow.broker", side_effect=[{"requests": 1}, {"error": "offline"}]):
                with self.assertRaisesRegex(Stop, "live document"):
                    confirm_live(out)
