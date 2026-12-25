"""Offline item checks must leave every original decision and excluded draft intact."""
from unittest import TestCase

from analysis.diagnostic_findings import findings, flow
from analysis.diagnostic_outcomes import describe
from briefgen.contracts import digest
from test_diagnostic_outcomes import scored
from test_q8_direct import CLAIM


class FindingsTests(TestCase):
    def test_first_error_can_hide_another_item_in_the_same_response(self):
        data = scored(bad_quote=True, extra_facts=[
            {**CLAIM, "location": "facts/f1", "replacement": "The scale gave a final reading of 50."}])
        panel = describe("matched", data)
        before = digest([data, panel])
        first, second = findings(panel, data)
        self.assertEqual(first["route"], "item_error")
        self.assertIn("unique witness", first["item_error"])
        self.assertEqual(second["route"], "role_rejected")
        self.assertIsNone(second["item_error"])
        self.assertEqual(second["role_error"], first["item_error"])
        self.assertFalse(second["parsed"] or second["role_verified"])
        self.assertEqual(second["actual"], "incomplete")
        self.assertEqual(before, digest([data, panel]))

    def test_valid_citation_and_invalid_text_get_different_explanations(self):
        data = scored(citation=True, conflict=True)
        rows = findings(describe("matched", data), data)
        self.assertEqual(flow(rows), [["matched", False, "text", 1, 0, 0, 0, 0, 0],
                                      ["matched", False, "citation", 0, 0, 2, 0, 0, 0]])
        text, *citations = rows
        self.assertFalse(text["source_bound"])
        self.assertTrue(text["unchanged_draft"])
        self.assertIn("unauthorized source", text["item_error"])
        for item in citations:
            self.assertEqual(item["unverified_roles"], "explanations")
            self.assertTrue(item["parsed"] and item["role_verified"])
            self.assertIsNone(item["final_quality"])
            self.assertIsNotNone(item["witness_offsets"])
        data = scored(citation=True)
        self.assertEqual([r["route"] for r in findings(describe("matched", data), data)],
                         ["attachment", "attachment"])

    def test_two_competing_proposals_can_share_a_single_writer(self):
        data = scored(competing=True)
        panel = describe("matched", data)
        rows = findings(panel, data)
        self.assertEqual([r["route"] for r in rows], ["writer", "writer"])
        self.assertEqual({r["writer"] for r in rows}, {"repair-01"})
        self.assertEqual(len({r["draft"] for r in rows}), 2)
        self.assertEqual(len({r["final_text"] for r in rows}), 1)
        panel["originals"][0]["proposals"][0]["quality"] = "unnecessary"
        with self.assertRaisesRegex(ValueError, "changed after grading"):
            findings(panel, data)
        data = scored()
        row, = findings(describe("matched", data), data)
        self.assertEqual((row["route"], row["final_text"]), ("sole", row["draft"]))
