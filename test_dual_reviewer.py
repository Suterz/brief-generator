from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import validate
from briefgen.reviewer_dual import claim_groups, prerequisite_sources
from briefgen.reviewer_v8 import review_bundle
from briefgen.semantic import repair_plan_schema
from test_reviewer_v8 import review_fixture


class DualReviewerTests(TestCase):
    def test_educational_batches_do_not_share_unauthorized_evidence(self):
        packets = [{"id": f"facts/f{i}", "kind": "fact", "text": str(i), "authorized": [ref]}
                   for i, ref in enumerate(("d1", "d2", "d1"))]
        groups = list(claim_groups(packets, {"d1": "One", "d2": "Two"}, 100, educational=True))
        self.assertEqual(groups, [[packets[0], packets[2]], [packets[1]]])

    def test_step_inherits_only_explicit_prerequisite_sources(self):
        content = {"introduction": {"fact_ids": ["f1"]}, "steps": [
            {"fact_ids": ["f2"], "requires": ["intro"]},
            {"fact_ids": ["f3"], "requires": []},
        ], "conclusion": {"fact_ids": [], "requires": ["step-1"]}}
        result = prerequisite_sources(content, {"f1": ["d1"], "f2": ["d2"], "f3": ["d3"]})
        self.assertEqual(result["steps/0"], {"d1"})
        self.assertEqual(result["steps/1"], set())
        self.assertEqual(result["conclusion"], {"d1", "d2"})

    def test_two_independent_decisions_preserve_a_challenge_and_never_promote_uncertainty(self):
        for support_status, challenge_status, expected in (
            ("supported", "counterexample", "reject"),
            ("supported", "clear", "accept"),
            ("uncertain", "clear", "withhold"),
        ):
            with self.subTest(expected=expected), TemporaryDirectory() as out:
                brief, pack, request, _, _ = review_fixture()
                brief["content"]["conclusion"]["explanation"] = "The heavier lift necessarily uses more energy."
                pack["passages"][0]["quote"] = "Energy equals load times travel height."
                pack["passages"].append({"id": "d2", "quote": "A heavier lift at short travel uses less energy."})
                requests = []

                class Call:
                    identity = {"model": "test"}

                    def __call__(self, name, skill, packet, schema, tokens):
                        requests.append(packet)
                        challenge = name.endswith("-challenge")
                        rows = {}
                        for row in packet["claims"]:
                            loc = row["id"]
                            decisive = loc == "conclusion[0]"
                            status = challenge_status if challenge and decisive else "clear" if challenge else (
                                support_status if decisive else "supported")
                            rows[loc] = {"status": status, "evidence_ids": ["d1"],
                                         "reason": "A heavier load can travel a shorter distance."}
                            if challenge:
                                rows[loc]["gap_ids"] = []
                        return rows

                result = review_bundle(Path(out), Call(), request, {}, pack, brief, "test", profile="dual")
                self.assertEqual(len(requests), 2)
                self.assertEqual(requests[0], requests[1])
                self.assertNotIn("d2", requests[0]["authorized_excerpts"])
                self.assertEqual(result["decision"], expected)
                record = next(group["result"]["conclusion[0]"] for group in result["prose"]
                              if "conclusion[0]" in group["result"])
                self.assertEqual(record["support"]["status"], support_status)
                self.assertEqual(record["challenge"]["status"], challenge_status)
                self.assertEqual(record["decision"], expected)

    def test_educational_review_separates_simplification_fact_error_and_citation_repair(self):
        quote = "An ideal ramp with no friction preserves mechanical energy."
        claim = "On an ideal frictionless ramp, mechanical energy is conserved."
        for support, challenge, witness, expected in (
            ("minor", "clear", "", "accept"),
            ("supported", "missing_premise", "", "reject"),
            ("citation_gap", "citation_gap", quote, "repair"),
            ("citation_gap", "citation_gap", "Not in the evidence.", "withhold"),
            ("unsupported", "citation_gap", quote, "withhold"),
        ):
            with self.subTest(expected=expected), TemporaryDirectory() as out:
                brief, pack, request, _, _ = review_fixture()
                brief["content"]["conclusion"]["explanation"] = claim
                pack["passages"].append({"id": "d2", "quote": quote})

                class Call:
                    identity = {"model": "test"}

                    def __call__(self, name, skill, packet, schema, tokens):
                        is_challenge = name.endswith("-challenge")
                        assessments = {}
                        for row in packet["claims"]:
                            target = row["id"] == "conclusion[0]"
                            status = (challenge if target else "clear") if is_challenge else (
                                support if target else "supported")
                            assessment = {"status": status, "evidence_ids": ["d1"],
                                          "reason": "Identify the premise or retained supporting passage.",
                                          "correction": "State explicitly that the ramp is frictionless."}
                            if is_challenge:
                                assessment.update(gap_ids=["d2"] if status == "citation_gap" else [],
                                                  gap_quote=witness if target else "")
                            assessments[row["id"]] = assessment
                        return validate(schema, assessments)

                result = review_bundle(Path(out), Call(), request, {}, pack, brief, "test",
                                       profile="educational")
                self.assertEqual(result["decision"], expected)
                if expected in {"reject", "repair"}:
                    finding, = result["findings"]
                    self.assertEqual(finding["exact_text"], claim)
                    self.assertTrue(finding["correction"])
                    self.assertEqual(finding["materiality"], "material" if expected == "reject" else "citation_only")

    def test_citation_only_plan_cannot_research_or_edit_wording(self):
        schema = repair_plan_schema(
            {"facts": [{"proposition": "Claim.", "evidence_ids": ["d1"]}]}, citation_only=True)
        plan = {"action": "revise", "reason": "Bind the supporting quote.", "witnesses": [],
                "fields": ["/facts/0/evidence_ids"]}
        validate(schema, plan)
        with self.assertRaises(ValueError):
            validate(schema, {**plan, "action": "research"})
        with self.assertRaises(ValueError):
            validate(schema, {**plan, "fields": ["/facts/0/proposition"]})
