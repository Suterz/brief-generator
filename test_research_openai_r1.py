from unittest import TestCase

from scripts.inspect_openai_r1 import standard_cost
from scripts.research_openai_r1 import estimate, final_text, payload_for


class OpenAIR1Tests(TestCase):
    def test_cost_counts_reasoning_in_provider_output_once(self):
        usage = {"input_tokens": 100, "output_tokens": 25,
                 "input_tokens_details": {"cached_tokens": 10, "cache_write_tokens": 20},
                 "output_tokens_details": {"reasoning_tokens": 20}}
        self.assertEqual(standard_cost(usage), 1764)

    def test_only_stateless_high_reasoning_request_fields_are_sent(self):
        messages = [{"role": "system", "content": "Fixed task."}, {"role": "user", "content": "Frozen brief."}]
        request = payload_for(messages, 16384)
        self.assertEqual(request["input"], messages)
        self.assertFalse(request["store"])
        self.assertEqual(request["reasoning"], {"effort": "high"})
        self.assertEqual(request["truncation"], "disabled")
        self.assertNotIn("tools", request)
        self.assertNotIn("previous_response_id", request)
        self.assertEqual(estimate(8000, 16384), 736640)

    def test_commentary_is_not_treated_as_a_completed_verdict(self):
        response = {"output": [
            {"phase": "commentary", "content": [{"type": "output_text", "text": "Accept?"}]},
            {"phase": "final_answer", "content": [{"type": "output_text", "text": "CLEAR"}]},
        ]}
        self.assertEqual(final_text(response), "CLEAR")
