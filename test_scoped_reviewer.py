from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.reviewer_scoped import LAW, formal_call, row_contract
from briefgen.reviewer_v8 import review_bundle
from test_reviewer_v8 import review_fixture


class ScopedReviewerTests(unittest.TestCase):
    def test_normal_entry_point_resolves_ids_and_withholds_uncertainty(self):
        brief, pack, request, _, _ = review_fixture()

        class Call:
            identity = {"model": "test"}

            def __call__(self, name, skill, packet, schema, tokens):
                return {row["id"]: {
                    "status": "uncertain" if row["id"].startswith("conclusion[") else "supported",
                    "evidence_ids": ["d1"], "gap_ids": [], "challenge": "none", "reason": "Test.",
                } for row in packet["items"]}

        with TemporaryDirectory() as folder:
            result = review_bundle(Path(folder), Call(), request, {}, pack, brief, "test", profile="scoped")
        self.assertEqual(result["decision"], "withhold")
        self.assertEqual(result["uncertain"], ["conclusion[0]"])
        self.assertEqual(result["resolved_witnesses"][0]["quote"], pack["passages"][0]["quote"])
        self.assertFalse(result["findings"])

    def test_gap_is_actionable_without_authorizing_uncited_support(self):
        item = {"allowed": ["s1"]}
        texts = {"s1": "Eligible.", "s2": "Uncited."}
        assessment = {"status": "requires_premise", "evidence_ids": ["s1"], "gap_ids": ["s2"]}
        self.assertIsNone(row_contract(item, assessment, texts))
        assessment.update(status="supported", evidence_ids=["s2"], gap_ids=[])
        self.assertIn("authorized", row_contract(item, assessment, texts))

    def test_scope_limit_does_not_require_a_source_asserting_its_absence(self):
        item = {"allowed": ["s1"]}
        assessment = {"status": "source_limit", "evidence_ids": [], "gap_ids": [], "challenge": "none"}
        self.assertIsNone(row_contract(item, assessment, {"s1": "A record."}))
        assessment["challenge"] = "dependency"
        self.assertIn("cannot carry", row_contract(item, assessment, {"s1": "A record."}))

    def test_prose_in_arithmetic_slot_earns_one_targeted_retry(self):
        calls = []
        law = {"expression": "x * y", "source_id": "s1",
               "variables": [{"name": "x", "meaning": "rate"}, {"name": "y", "meaning": "time"}]}

        def call(name, skill, packet, schema, tokens):
            calls.append(name)
            if name.endswith("-contract"):
                self.assertIn("Only arithmetic", packet["contract_correction"]["error"])
                return {"law": {**law, "assumptions": []}}
            return {"law": {**law, "assumptions": [{"left": "x", "operator": "=", "right": "an hourly rate"}]}}

        self.assertEqual(formal_call(call, "law", None, {}, "law", LAW, "expression")["assumptions"], [])
        self.assertEqual(calls, ["law", "law-contract"])
