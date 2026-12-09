from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import digest, save
from scripts.diagnose_semantic_capability import REASONING_BUDGET, assess_capture, capped_cases


class SemanticCapabilityDiagnosticTests(TestCase):
    def test_retry_selects_only_capped_requests_and_preserves_original_packet_identity(self):
        packets = {"success": [], "capped": ["claim"], "runtime": []}
        key = {label: {"repeat": label != "runtime"} for label in packets}
        with TemporaryDirectory() as location:
            root = Path(location)
            save(root / "config.json", {"packets_sha256": digest(packets), "key_sha256": digest(key),
                                       "reasoning_budget": REASONING_BUDGET})
            for phase in ("primary", "repeat"):
                (root / phase).mkdir()
                records = {"success": {"scorable": True},
                           "capped": {"scorable": False, "reasoning_tokens": REASONING_BUDGET}}
                if phase == "primary":
                    records["runtime"] = {"scorable": False, "reasoning_tokens": None}
                save(root / phase / "metrics.json", records)
            self.assertEqual(capped_cases(root, packets, key), {"primary": ["capped"], "repeat": ["capped"]})
            with self.assertRaisesRegex(ValueError, "exactly the original"):
                capped_cases(root, {**packets, "capped": ["different claim"]}, key)

    def test_scoring_requires_active_reasoning_and_complete_input_and_output(self):
        budget = {"rendered_tokens": 1500, "max_completion": 7600}
        receipt = {"status": "complete", "finish_reason": "stop", "reasoning_chars": 180,
                   "final_chars": 90, "reasoning_tokens": 220,
                   "usage": {"prompt_tokens": 1501, "completion_tokens": 260}}
        self.assertTrue(assess_capture(receipt, budget))
        for change in ({"reasoning_chars": 0}, {"reasoning_tokens": REASONING_BUDGET},
                       {"finish_reason": "length"}, {"server_truncated": True},
                       {"usage": {"prompt_tokens": 1200, "completion_tokens": 260}},
                       {"usage": {"prompt_tokens": 1501, "completion_tokens": 7600}}):
            with self.subTest(change=change):
                self.assertFalse(assess_capture({**receipt, **change}, budget))
