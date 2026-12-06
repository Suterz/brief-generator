import unittest

from briefgen.proof_refs import validate_dependencies
from scripts.probe_focused_review import case_premises


class ProofReferenceTests(unittest.TestCase):
    def test_target_and_unverified_neighbor_cannot_be_premises(self):
        packet = {"claim": "The first tank empties sooner.",
                  "field": ["The outlet is wide.", "The first tank empties sooner."],
                  "preceding_field": ["The other tank drains slowly."],
                  "case": {"example": {"assumptions": "The first tank empties sooner.",
                                       "scenario": "Two tanks start full."}}}
        self.assertEqual(case_premises(packet), {})
        packet["case"]["example"]["assumptions"] = "Both tanks start at the same pressure."
        self.assertEqual(case_premises(packet),
                         {"p1": {"role": "stipulated_assumption",
                                 "text": "Both tanks start at the same pressure."}})

    def test_direct_and_indirect_circular_dependencies_fail(self):
        nodes = {"a": {"role": "target", "text": "The cell stays closed."},
                 "b": {"role": "verified_intermediate", "text": "Pressure stays constant.",
                       "depends_on": ["c"]},
                 "c": {"role": "verified_fact", "text": "The seal does not open.",
                       "depends_on": ["a"]}}
        for roots in (["a"], ["b"]):
            with self.subTest(roots=roots), self.assertRaisesRegex(ValueError, "circular"):
                validate_dependencies("a", nodes, roots)
        nodes["c"]["depends_on"] = ["b"]
        with self.assertRaisesRegex(ValueError, "circular"):
            validate_dependencies("a", nodes, ["b"])
        nodes["c"] = {"role": "source_unit", "text": "The rupture threshold is 2 bars."}
        validate_dependencies("a", nodes, ["b"])
