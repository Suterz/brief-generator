import unittest

from briefgen.arithmetic import check_counterexample
from briefgen.reviewer_v8 import _derivation_check


class DerivationVerificationTests(unittest.TestCase):
    def test_result_alone_cannot_match_a_stored_derivation(self):
        stored = [{"expression": "1 + 2", "result": "3"}]
        self.assertEqual(_derivation_check("1 + 2", stored)[0], "arithmetic_verified")
        self.assertEqual(_derivation_check("3", stored, ["span"])[0], "invalid")
        self.assertEqual(_derivation_check("1 + 2", [{**stored[0], "result": "4"}])[0], "invalid")
        self.assertEqual(_derivation_check("M * y / I = M * z / I", stored, ["span"])[0],
                         "equation_unverified")
        self.assertEqual(_derivation_check("The change follows from the stated premises.", [], ["span"])[0],
                         "semantic_only")

    def test_verifies_numeric_counterexamples_only_inside_assumptions(self):
        claim = {"left": "x * y", "operator": "<=", "right": "x"}
        assumption = {"left": "x", "operator": ">", "right": "0"}
        self.assertEqual(check_counterexample(claim, {"x": "1/3", "y": "2"}, [assumption]),
                         "verified_counterexample")
        self.assertEqual(check_counterexample(claim, {"x": -2, "y": "1/2"}, [assumption]),
                         "outside_assumptions")
        self.assertEqual(check_counterexample(claim, {"x": 2, "y": "1/2"}, [assumption]),
                         "satisfies_claim")
        with self.assertRaises(ValueError):
            check_counterexample({**claim, "left": "round(x)"}, {"x": 2, "y": 1}, [assumption])
