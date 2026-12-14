from unittest import TestCase

from scripts.research_q8_clean_gate import adapted_messages
from scripts.research_q8_final_contracts import BINDING, single_replacement_result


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
