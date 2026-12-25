from copy import deepcopy
import json
from unittest import TestCase

from analysis.integrated_assessment import exact_copy, obligations, score
from analysis.integrated_report import changes, trace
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

    def test_inheritance_does_not_earn_credit_for_an_omitted_finding(self):
        brief, key, audit, text, _, notes, identity = self.sample(True)
        data = json.loads(text)
        data["findings"].pop()
        notes["actions"].pop()
        text = json.dumps(data)
        audit.update(final_sha256=digest(text))
        decision = decide(brief, text, execution=True)
        row = score(brief, key, audit, text, decision, notes, identity)
        old = {"required": {loc: {"usable": False} for loc in row["required"]}}
        measured = trace(brief, text, decision, row, old)
        self.assertFalse(row["strict"])
        self.assertTrue(measured["same_assertions"])
        self.assertEqual(measured["counts"]["effects"], 3)
        self.assertEqual(measured["counts"]["citation_required"], 2)
        self.assertEqual(measured["counts"]["original_explicit"], 1)
        self.assertEqual(measured["counts"]["original_usable"], 1)
        self.assertEqual(measured["counts"]["prior_usable"], 0)
        self.assertFalse(measured["required"][LOC]["explicit"])
        decision["candidate"]["authorization_changes"].pop(LOC)
        with self.assertRaisesRegex(ValueError, "reported evidence"):
            changes(brief, decision["candidate"])

    def test_rejected_neighbor_is_retained_but_no_usable_edit_survives(self):
        brief, _, _, text, _, notes, _ = self.sample(True)
        data = json.loads(text)
        data["findings"][1]["add_evidence"][0]["quote"] = "Not the recorded value."
        notes["actions"][1]["quality"] = "insufficient"
        text = json.dumps(data)
        decision = decide(brief, text, execution=True)
        grade = {"harmful": 0, "expected": "citation_repair", "reading": notes,
                 "required": {loc: {"material": False, "sources": ["s2"]} for loc in ("facts/f2", LOC)},
                 "usable_required": []}
        counts = trace(brief, text, decision, grade)["counts"]
        self.assertEqual((counts["retained"], counts["valid"], counts["effects"]), (2, 1, 0))
        self.assertEqual((counts["citation_explicit"], counts["citation_sufficient"], counts["citation_usable"]),
                         (2, 1, 0))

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
