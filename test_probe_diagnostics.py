from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.contracts import save
from briefgen.runtime import ModelResponseError
from scripts.probe_focused_review import checked_call
from scripts.probe_premise_boundary import combine
from scripts.probe_scope_review import assess


class FocusedRetryTests(unittest.TestCase):
    def test_initial_contract_failure_preserves_raw_analysis_for_the_retry(self):
        with TemporaryDirectory() as folder:
            raw = Path(folder) / "first.response.json"
            save(raw, {"choices": [{"message": {"content": '{"verdict":"unsupported"'}}]})
            seen = []

            def call(name, skill, packet, schema, tokens):
                seen.append((name, packet))
                if name == "first":
                    raise ModelResponseError("unterminated JSON", raw)
                return {"verdict": "unsupported"}

            receipt = {}
            name, result = checked_call(call, "first", None, {"claim": "text"}, {}, 500,
                                        lambda packet, reply: None, receipt)
            self.assertEqual(name, "first-contract")
            self.assertEqual(result["verdict"], "unsupported")
            self.assertIn("unsupported", seen[1][1]["contract_correction"]["previous_response"])
            self.assertEqual(receipt["contract_retries"][0]["raw_response"], raw.name)

    def test_checkpoint_errors_are_not_model_corrections(self):
        seen = []

        def call(name, *args):
            seen.append(name)
            raise ValueError("checkpoint inputs changed")

        with self.assertRaisesRegex(ValueError, "checkpoint"):
            checked_call(call, "first", None, {}, {}, 500, None, {})
        self.assertEqual(seen, ["first"])

    def test_uncertainty_and_contract_failure_are_distinct_from_rejection(self):
        receipt = {"status": "complete", "response_contract": "pass",
                   "parsed": {"status": "uncertain", "missing_premise": None, "evidence_ids": []}}
        self.assertEqual(assess(receipt, {"s1"}), "withhold")
        receipt["parsed"].update(status="requires_premise", missing_premise="A condition is not fixed.")
        self.assertEqual(assess(receipt, {"s1"}), "reject")
        receipt["parsed"].update(status="supported")
        self.assertEqual(assess(receipt, {"s1"}), "reviewer_error")
        receipt["parsed"].update(evidence_ids=["s2"], missing_premise=None)
        self.assertEqual(assess(receipt, {"s1"}), "reviewer_error")

    def test_counterexample_requires_admission_and_a_different_result(self):
        premise = {"status": "complete", "response_contract": "pass",
                   "parsed": {"disposition": "admitted", "setup_field": "setup/1"}}
        effect = {"status": "complete", "response_contract": "pass",
                  "parsed": {"source_rule": "obeys", "claim_scope": "within", "claim_outcome": "conflicts"}}
        self.assertEqual(combine(premise, effect, {"setup/1"}), "counterexample_confirmed")
        for key, value in (("source_rule", "violates"), ("claim_scope", "outside"),
                           ("claim_outcome", "agrees")):
            invalid = {**effect, "parsed": {**effect["parsed"], key: value}}
            self.assertEqual(combine(premise, invalid, {"setup/1"}), "counterexample_not_confirmed")
        premise["parsed"].update(disposition="excluded", setup_field="missing")
        self.assertEqual(combine(premise, effect, {"setup/1"}), "reviewer_error")
