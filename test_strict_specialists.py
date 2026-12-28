import json
import unittest

from briefgen.contracts import digest
from scripts import research_q8_strict as study


class StrictSpecialists(unittest.TestCase):
    def test_conflicting_citation_instructions_are_absent(self):
        for role in study.ROLES:
            instruction = study.instruction(role)
            self.assertIn("retained passages together", instruction)
            self.assertNotIn("citation repair", instruction)
            self.assertNotIn("source_quote", instruction)
            self.assertNotIn("authorized excerpt", instruction)

    def test_evidence_can_add_value_or_block_without_changing_shared_results(self):
        found = {"location": "conclusion[0]", "reason": "The recorded value is 3.", "replacement": "The value is 3."}
        roles = {
            "recorded_facts": {"errors": [], "unresolved": [], "items": []},
            "explanations": {"errors": [], "unresolved": [], "items": []},
            "evidence": {"errors": [], "unresolved": [], "items": [{"submitted": found}]},
        }
        before = digest(roles)
        self.assertEqual(study.aggregate(roles, include_evidence=True)["status"], "correction")
        self.assertEqual(study.aggregate(roles, include_evidence=False)["status"], "accept")
        self.assertEqual(digest(roles), before)
        roles["evidence"]["unresolved"].append("Which record verifies the reading?")
        self.assertEqual(study.aggregate(roles, include_evidence=True)["status"], "withhold")

    def test_writer_keeps_first_submission_when_invalid(self):
        answer = {"action": "withhold", "justification": "A record is missing.", "replacement": "Guess."}
        outcome = study.parse(json.dumps(answer), study.REPAIR_SCHEMA, None, execution=True, writer=True)
        self.assertEqual(outcome["submitted"], answer)
        self.assertTrue(outcome["errors"])

    def test_exact_duplicates_do_not_require_a_writer(self):
        item = {"replacement": "The sample contains 4 g.", "location": "facts/f2"}
        proposals = [{**item, "reason": "The record gives 4 g.", "role": "evidence"},
                     {**item, "reason": "The old value was wrong.", "role": "recorded_facts"}]
        self.assertEqual(study.distinct_edits(proposals), [item])
