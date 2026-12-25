from copy import deepcopy
import json
from unittest import TestCase

from analysis.integrated_assessment import exact_copy, obligations, score
from briefgen.contracts import digest
from briefgen.reviewer_integrated import decide
from test_integrated_reviewer import action, attach, revision
from test_q8_resolution import LOC, READING


class AssessmentTests(TestCase):
    def sample(self, citation=False):
        brief = revision(citation)
        items = [attach("facts/f2"), attach(LOC)] if citation else [action(replacement=READING)]
        key = {"subject": "scale", "expected": "citation_repair" if citation else "material_correction",
               "category": "citation" if citation else "fact"}
        text = json.dumps({"basis": "Compare the reported reading of 50.", "findings": items, "unresolved": []})
        decision = decide(brief, text, execution=True)
        note = {"identity": "review", "science": "correct", "premises": True, "compatible": True,
                "evidence": True, "educational": True, "faithful": True, "preserved": True,
                "basis": "The only cited reading is 50.", "auxiliary_errors": [],
                "actions": [{"item_sha256": digest(item), "quality": "sufficient", "harmful": False,
                             "warranted": True, "basis": "Supplies the correct reading."} for item in items]}
        audit = {"final_sha256": digest(text), "execution": True, "contract": "pass"}
        return brief, key, audit, text, decision, note, "review"

    def test_coverage_native_and_prospective(self):
        for citation in (False, True):
            row = score(*self.sample(citation))
            self.assertTrue(row["strict"])
            self.assertEqual(set(row["usable_required"]), row["required"].keys())
        expected = obligations({"topic": "28", "expected": "citation_repair"})
        self.assertEqual(set(expected), {"facts/f4", "steps/1[1]", "terms/2"})
        self.assertTrue(all(item == {"material": False, "sources": ["d5-4-58"]} for item in expected.values()))

    def test_independent_assessments_never_follow_disposition_alone(self):
        for axis in ("premises", "compatible", "evidence", "educational", "faithful", "preserved"):
            sample = self.sample()
            sample[-2][axis] = False
            row = score(*sample)
            self.assertTrue(row["matched"])
            self.assertFalse(row["strict"])
        sample = self.sample()
        sample[-2]["actions"][0].update(quality="insufficient", harmful=True)
        row = score(*sample)
        self.assertTrue(row["science"])
        self.assertFalse(row["repair"])
        self.assertFalse(row["strict"])
        self.assertEqual(row["harmful"], 1)

    def test_incomplete_readings_and_stale_finals_are_rejected(self):
        for damage in ("proposal", "response", "identity", "science"):
            sample = self.sample(True)
            if damage == "proposal":
                sample[-2]["actions"].pop()
            elif damage == "response":
                sample[2]["final_sha256"] = "different"
            elif damage == "identity":
                sample[-2]["identity"] = "different"
            else:
                sample[2]["execution"] = False
            with self.assertRaises(ValueError):
                score(*sample)

    def test_unrelated_revision_change_or_missing_witness_disqualifies(self):
        sample = self.sample(True)
        before, key, _, _, decision, _, _ = sample
        altered = deepcopy(decision)
        packet = altered["candidate"]["packet"]
        packet["complete_brief"]["facts"][0]["scope"] = "Unrelated change."
        altered["candidate"]["revision"] = digest(packet)
        self.assertFalse(exact_copy(before, altered, key))
        decision["items"][0]["witnesses"].clear()
        row = score(*sample)
        self.assertFalse(row["faithful"])
        self.assertFalse(row["strict"])
