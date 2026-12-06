from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.reviewer_scoped import row_contract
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
