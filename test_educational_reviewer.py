import json
import unittest

from briefgen.reviewer_integrated import decide
from scripts import research_q8_educational as educational
from test_integrated_reviewer import rebuild, revision


class EducationalReviewer(unittest.TestCase):
    def setUp(self):
        self.revision = revision()

    def decide(self, edits=(), unresolved=(), execution=True):
        return decide(self.revision, json.dumps({"edits": list(edits), "unresolved": list(unresolved)}),
                      execution=execution, packet_evidence=True, minimal=True)

    def test_acceptance_needs_no_generated_explanation(self):
        decision = self.decide()
        self.assertEqual(decision["decision"], "accept")
        self.assertNotIn("basis", decision)
        self.assertEqual(self.decide(execution=False)["decision"], "incomplete")

    def test_unresolved_information_blocks_a_valid_edit(self):
        edit = {"location": "conclusion[0]", "replacement": "The rain gauge shows 50 mm."}
        decision = self.decide([edit], ["Which gauge was measured?"])
        self.assertEqual(decision["decision"], "withhold")
        self.assertEqual(decision["items"][0]["submitted"], edit)
        self.assertNotIn("candidate", decision)

    def test_incompatible_edits_block_atomically(self):
        edit = {"location": "conclusion[0]", "replacement": "The rain gauge shows 50 mm."}
        decision = self.decide([edit, {**edit, "replacement": "The rain gauge shows 21 mm."}])
        self.assertEqual(decision["decision"], "incomplete")
        self.assertEqual(len(decision["items"]), 2)
        self.assertNotIn("candidate", decision)

    def test_only_the_expression_and_result_change_and_repeated_operands_survive(self):
        packet = self.revision.packet
        packet["complete_brief"]["derivations"] = [
            {"id": "calc-a", "expression": "30 * 2", "result": "60", "operands": ["s1", "s1"]}
        ]
        self.revision = rebuild(packet)
        edit = {"location": "derivations/calc-a", "calculation": {"expression": "30 * 3", "result": "90"}}
        result = self.decide([edit])
        self.assertEqual(result["decision"], "material_correction")
        self.assertEqual(result["candidate"]["packet"]["complete_brief"]["derivations"], [
            {"id": "calc-a", "expression": "30 * 3", "result": "90", "operands": ["s1", "s1"]}
        ])
        edit["calculation"]["result"] = "91"
        self.assertEqual(self.decide([edit])["decision"], "incomplete")

    def test_length_comparison_changes_only_system_text(self):
        long, short = (educational.request_for(self.revision, i) for i in (5, 6))
        self.assertEqual(len(short["messages"][0]["content"].split()), 102)
        self.assertEqual(len(long["messages"][0]["content"].split()), 218)
        short["messages"][0] = long["messages"][0]
        self.assertEqual(short, long)
        user = json.loads(short["messages"][1]["content"])
        self.assertNotIn("assignment", user)
        self.assertEqual(user["retained_excerpts"], self.revision.packet["retained_excerpts"])
        self.assertEqual(user["original_request"], self.revision.packet["original_request"])
        self.assertEqual(set(user["locations"]), self.revision.targets.keys())

    def test_old_instruction_is_unmodified_in_the_metadata_ablation(self):
        original, projected = (educational.request_for(self.revision, i) for i in (0, 1))
        self.assertEqual(original["messages"][0], projected["messages"][0])
        self.assertEqual(original["response_format"], projected["response_format"])
