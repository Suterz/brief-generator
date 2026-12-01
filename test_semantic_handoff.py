from copy import deepcopy
import unittest

from briefgen.protocol import assignment_with_ids
from briefgen.semantic import patch_content


class SemanticHandoffTests(unittest.TestCase):
    def test_opaque_ids_do_not_change_the_assignment(self):
        original = {"clarification": None, "requirements": [{"id": "R1", "question": "What happens?"}],
                    "searches": ["one query", "another query"]}
        assigned = assignment_with_ids(original)
        self.assertEqual(assigned["requirements"], [{"id": "req-1", "question": "What happens?"}])
        original["requirements"].append({"id": "r1", "question": "Where?"})
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            assignment_with_ids(original)

    def test_targeted_patch_does_not_rebuild_the_example_or_calculations(self):
        brief = {"steps": [{"explanation": "Incorrect", "id": "step-1"}],
                 "example": {"result": "65 knots"},
                 "derivations": [{"expression": "50 + 10 + 5", "result": "65"}]}
        before = deepcopy(brief)
        patch = {"/steps/0/explanation": "Corrected"}
        revised = patch_content(lambda *_: patch, brief, {}, {"fields": list(patch)}, [], 1)
        self.assertEqual(brief, before)
        self.assertEqual(revised["derivations"], before["derivations"])
        self.assertEqual(revised["example"], before["example"])
        self.assertEqual(revised["steps"][0]["explanation"], "Corrected")
