from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from briefgen.contracts import TEXT, save, validate
from briefgen.runtime import generation_schema
from briefgen.workflow import Stop, confirm_live, missing_decision


class ResearchControls(unittest.TestCase):
    def test_vague_request_requires_caller_but_public_unknown_does_not(self):
        self.assertIsNotNone(missing_decision({"audience": "Everyone", "prior": "unknown",
                                               "objective": "Learn about batteries"}))
        self.assertIsNone(missing_decision({"audience": "Photographers", "prior": "See shadows",
                                           "objective": "Explain why the shadow edge softens"}))

    def test_generation_compatibility_preserves_full_validation(self):
        self.assertNotIn("pattern", generation_schema(TEXT))
        with self.assertRaises(ValueError):
            validate(TEXT, "   ")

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
