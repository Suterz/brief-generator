from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from analysis.educational_severity import grade
from briefgen.contracts import digest
from scripts import research_q8_r4_educational as campaign
from scripts import research_q8_r4_repeatability as repeat


class EducationalSeverityTests(TestCase):
    def setUp(self):
        self.series = "case-05"
        self.report = {"cases": {
            self.series: {"revision": "final", "status": "accept",
                          "reviews": [{"decision": "edit", "candidate": "final"}, {"decision": "accept"}]},
        }}
        self.note = {"revision": "final", "basis": "The ordinary method is clear.", "obligations": {},
                     "terminal": [], "reviews": [{"decision": "edit", "proposed": [], "applied": []},
                                                 {"decision": "accept", "proposed": [], "applied": []}]}
        self.reading = {"policy": "policy", "reference": "reference", "reader": "Independent reading",
                        "cases": {self.series: self.note}}

    def score(self):
        self.reading["report"] = digest(self.report)
        return grade(self.report, self.reading, policy="policy", reference="reference",
                     expected=[self.series], obligations={})

    def test_harmless_changes_count_without_failing(self):
        finding = {"severity": "secondary", "assertion": "The pigment is brushed onto the color block.",
                   "interpretation": "The materials and application are the same.",
                   "defect": "The correct detail has already been explained.",
                   "consequence": "Redundant wording; no misleading takeaway.",
                   "documentary": "No record-only scope; the retained passage also describes this."}
        self.note["reviews"][0]["applied"].append(finding)
        result = self.score()
        self.assertTrue(result["passed"])
        self.assertEqual(result["secondary"], 1)

    def test_recovered_harm_still_blocks(self):
        finding = {"severity": "mandatory", "assertion": "Both stacks traveled together.",
                   "interpretation": "The trial observed one joint trip.",
                   "defect": "The supplied trial leaves the trip count unknown.",
                   "consequence": "Learner mistakes an open possibility for a recorded result.",
                   "documentary": "The original request is explicitly limited to the record."}
        self.note["reviews"][0]["applied"].append(finding)
        result = self.score()
        self.assertFalse(result["passed"])
        self.assertEqual(result["sound"], 1)
        self.assertEqual(result["applied_regressions"], 1)
        self.note["terminal"].append(finding)
        self.assertEqual(self.score()["false_acceptance"], 1)

    def test_ambiguity_and_incomplete_execution_both_block(self):
        self.note["terminal"] = [{key: "Needs independent adjudication." for key in
                                  ("assertion", "interpretation", "defect", "consequence", "documentary")}]
        self.note["terminal"][0]["severity"] = "ambiguous"
        self.assertFalse(self.score()["passed"])
        self.note["terminal"] = []
        self.report["cases"][self.series]["status"] = "incomplete"
        outcome = self.score()
        self.assertEqual(outcome["sound"], 1)
        self.assertFalse(outcome["passed"])

    def test_stale_readings_and_nonexistent_applications_are_rejected(self):
        self.note["revision"] = "previous revision"
        with self.assertRaisesRegex(ValueError, "stale revision"):
            self.score()
        self.note["revision"] = "final"
        self.note["reviews"][1]["applied"] = [None]
        with self.assertRaisesRegex(ValueError, "nonexistent application"):
            self.score()

    def test_campaign_never_calls_intervention_builder(self):
        original = object()
        expected = {"policy": "R4", "seed": 2437}
        with patch.object(repeat, "request_for", side_effect=AssertionError("intervention requested")), \
             patch.object(repeat.educational, "request_for", return_value=deepcopy(expected)) as build:
            self.assertEqual(campaign.request_for(original, 2437), expected)
            build.assert_called_once_with(original, 4, seed=2437)
