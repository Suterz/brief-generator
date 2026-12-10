from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import digest, save
from scripts.inspect_openai_r1 import standard_cost
from scripts.research_openai_baseline import INSTRUCTION, verify_scope_continuity
from scripts.research_openai_r1 import estimate, final_text, payload_for
from scripts.research_openai_scope import freeze
from scripts.research_holistic import messages_for


class OpenAIR1Tests(TestCase):
    def test_new_campaign_requires_exact_prior_user_message(self):
        with TemporaryDirectory() as folder:
            prior = Path(folder)
            packet = {"complete_brief": {"conclusion": "An unchanged teaching result."}}
            packets = {"historic": packet}
            key = {"historic": {"bundle_sha256": "known", "split": "historical"}}
            save(prior / "grading-key.json", {"scope-01": {"bundle_sha256": "known"}})
            save(prior / "requests.json", {"scope-01": {"input": messages_for(packet, INSTRUCTION)}})
            verify_scope_continuity(packets, key, prior)
            packet["complete_brief"]["conclusion"] = "An altered result."
            with self.assertRaisesRegex(ValueError, "user message changed"):
                verify_scope_continuity(packets, key, prior)

    def test_scope_panel_changes_only_system_instruction_and_excludes_focused_inputs(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            keys, jobs, captures = {}, {}, {}
            for i, (topic, variant) in enumerate(
                    (("01", "flawed"), ("01", "accepted"), ("28", "flawed"), ("28", "accepted")), 1):
                label = f"prior-{i}"
                messages = [{"role": "system", "content": "Old scope"},
                            {"role": "user", "content": f"{{\n  \"case\": {i}\n}}"}]
                keys[label] = {"topic": topic, "variant": variant, "arm": "holistic",
                               "messages_sha256": digest(messages)}
                jobs[label] = payload_for(messages, 16384)
                captures[label] = {"scorable": True, "model": "gpt-6.2-astra"}
            keys["not-in-scope"] = {"arm": "focused"}
            save(out / "grading-key.json", keys)
            save(out / "requests.json", jobs)
            save(out / "summary.json", {"captures": captures})
            changed, grading = freeze(out)
            self.assertEqual(len(changed), 4)
            for label, payload in changed.items():
                original = jobs[grading[label]["baseline"]]
                self.assertNotEqual(payload["input"][0], original["input"][0])
                self.assertEqual({**payload, "input": original["input"]}, original)
                self.assertEqual(payload["input"][1], original["input"][1])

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
