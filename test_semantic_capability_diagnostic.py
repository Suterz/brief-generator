from unittest import TestCase

from scripts.diagnose_semantic_capability import REASONING_BUDGET, assess_capture


class SemanticCapabilityDiagnosticTests(TestCase):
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
