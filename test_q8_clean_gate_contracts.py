from unittest import TestCase

from scripts.research_q8_clean_gate import adapted_messages
from scripts.research_q8_final_contracts import BINDING, single_replacement_result
from scripts.research_holistic import complete_capture
from scripts.research_decomposed_reviewer import check_witnesses


class Q8CleanGateContractTests(TestCase):
    def test_single_edit_recovers_implicit_case_but_not_a_wrong_target(self):
        status = {"scorable": True, "status": "complete"}
        good = "EDIT|conclusion[0]|Report the measured result.|The cited record supports it."
        report = single_replacement_result(good, status, "dev-01", "conclusion[0]")
        self.assertTrue(report["verified"])
        self.assertEqual(report["proposals"]["dev-01"]["replacement"], "Report the measured result.")
        for bad in (good.replace("conclusion[0]", "conclusion[1]"), "dev-02|" + good, good + "\n" + good):
            with self.subTest(bad=bad):
                self.assertFalse(single_replacement_result(bad, status, "dev-01", "conclusion[0]")["verified"])
        self.assertFalse(single_replacement_result(
            good, {"scorable": False, "status": "complete"}, "dev-01", "conclusion[0]")["verified"])

    def test_binding_contract_uses_retained_excerpt_ids_without_changing_user_message(self):
        messages = [
            {"role": "system", "content": "Review the bound evidence."},
            {"role": "user", "content": '{"retained_excerpts":[{"id":"doc-1"},{"id":"doc-2"}]}'},
        ]
        updated = adapted_messages("bindings", messages, batched=False, single_repair=True)
        self.assertEqual(updated[1:], messages[1:])
        self.assertEqual(updated[0]["content"], messages[0]["content"] + BINDING.format(ids="doc-1, doc-2"))
        self.assertEqual(adapted_messages("bindings", messages, batched=False), messages)

    def test_zero_reasoning_only_passes_with_complete_uncapped_execution(self):
        response = {"status": "complete", "finish_reason": "stop", "server_truncated": False,
                    "final_chars": 50, "reasoning_chars": 0, "reasoning_tokens": 0,
                    "usage": {"prompt_tokens": 1000, "completion_tokens": 30}}
        ready = {"rendered_tokens": 1000, "completion_limit": 13800}
        self.assertFalse(complete_capture(response, ready, "deepseek-q8", reasoning_budget=12000))
        self.assertTrue(complete_capture(response, ready, "deepseek-q8", reasoning_budget=12000,
                                         require_trace=False))
        for change in ({"reasoning_tokens": 12000}, {"finish_reason": "length"}, {"server_truncated": True},
                       {"final_chars": 0}, {"usage": {"prompt_tokens": 900, "completion_tokens": 30}},
                       {"reasoning_tokens": None,
                        "usage": {"prompt_tokens": 1000, "completion_tokens": 12100}}):
            with self.subTest(change=change):
                self.assertFalse(complete_capture({**response, **change}, ready, "deepseek-q8",
                                                  reasoning_budget=12000, require_trace=False))

    def test_single_edit_accepts_an_implicit_target_but_not_the_wrong_locator(self):
        status = {"scorable": True, "status": "complete"}
        for text, verified in (
            ("EDIT|The record does not decide the count.|The bag totals are unknown.", True),
            ("EDIT|conclusion|The record does not decide the count.|The bag totals are unknown.", True),
            ("EDIT|steps/0|The record does not decide the count.|The bag totals are unknown.", False),
        ):
            with self.subTest(text=text):
                row = single_replacement_result(text, status, "case", "conclusion[0]",
                                                implicit_target=True, section_alias="conclusion")
                self.assertEqual(row["verified"], verified)

    def test_locator_alone_is_not_accepted_as_implicit_replacement_text(self):
        status = {"scorable": True, "status": "complete"}
        for locator in ("conclusion[9]", "`steps/0[1]`", "facts/f4", "conclusion"):
            with self.subTest(locator=locator):
                row = single_replacement_result(
                    f"EDIT|{locator}|The totals do not justify the ranking.", status,
                    "case", "conclusion[0]", implicit_target=True, section_alias="conclusion")
                self.assertFalse(row["verified"])
                self.assertIn("not replacement teaching text", row["protocol_error"])

    def test_combined_check_text_preserves_scope_without_accepting_unknown_evidence(self):
        packet = {"citation_map": {"a": {}, "b": {}}, "retained_excerpts": [{"id": "s1"}]}
        text = ("CHECK|a|s1|Evidence and its scope in one field.\n"
                "CHECK|b|s1|Evidence.|Contrast.\nCLEAR|No binding gap.")
        verdict, checks = check_witnesses(text, packet, combined_check_text=True)
        self.assertEqual(verdict, "CLEAR|No binding gap.")
        self.assertIsNone(checks[0]["contrast"])
        with self.assertRaisesRegex(ValueError, "unknown source"):
            check_witnesses(text.replace("a|s1", "a|unassigned"), packet, combined_check_text=True)
