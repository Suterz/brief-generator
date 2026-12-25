from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from briefgen import semantic
from briefgen.contracts import read, save
from briefgen.protocol import assignment_with_ids
from briefgen.semantic import patch_content, prompt_passage
from briefgen.workflow import Stop


class SemanticHandoffTests(unittest.TestCase):
    def test_prompt_keeps_the_whole_context_without_repeating_the_quote(self):
        span = {"quote": "except years divisible by 400", "context": "rule: except years divisible by 400.",
                "start": 12, "end": 41}
        prompt = prompt_passage(span)
        self.assertNotIn("context", prompt)
        self.assertEqual(prompt["before_quote"] + prompt["quote"] + prompt["after_quote"], span["context"])
        self.assertEqual((prompt["start"], prompt["end"]), (span["start"], span["end"]))

    def test_opaque_ids_do_not_change_the_assignment(self):
        original = {"clarification": None, "requirements": [{"id": "R1", "question": "What happens?"}],
                    "searches": ["one query", "another query"]}
        assigned = assignment_with_ids(original)
        self.assertEqual(assigned["requirements"], [{"id": "req-1", "question": "What happens?"}])
        original["requirements"].append({"id": "r1", "question": "Where?"})
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            assignment_with_ids(original)

    def test_first_draft_uses_the_current_research_revision(self):
        request = {"material": []}
        assignment = {"requirements": [{"id": "rule", "question": "When can the crate leave?"}]}
        evidence = {"passages": [], "sources": []}
        seen = []

        def draft(name, _skill, packet, _schema, _tokens):
            self.assertEqual(name, "synthesize-01")
            seen.append(packet)
            raise Stop("test", "Captured the input before authoring.")

        with TemporaryDirectory() as folder:
            out = Path(folder)
            for i in (1, 4, 5):
                save(out / f"support-{i:02}.json",
                     {"support_notes": [{"claim": f"Note {i}"}], "open_gaps": [f"Gap {i}"]})
            for i in (1, 4):
                with self.assertRaises(Stop):
                    semantic.run(out, draft, request, assignment, [], research_revision=i,
                                 completed_evidence=evidence)
            self.assertEqual(seen[0]["support_notes"], [{"claim": "Note 1"}])
            self.assertEqual(seen[0]["research_open_gaps"], ["Gap 1"])
            self.assertEqual(seen[1]["support_notes"], [{"claim": "Note 1"}, {"claim": "Note 4"}])
            self.assertEqual(seen[1]["research_open_gaps"], ["Gap 4"])
            self.assertEqual(seen[1]["passages"], [])
            self.assertEqual(seen[1]["unmapped"], ["rule"])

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

    def test_reconsider_cannot_bypass_an_exact_check_even_with_a_literal_witness(self):
        brief = {"revision": 1, "content": {"derivations": [{"result": "90"}]}}
        evidence = {"passages": [], "sources": []}
        plan = {"action": "reconsider", "reason": "The number is rounded.", "fields": [],
                "witnesses": [{"path": "/derivations/0/result", "quote": "90"}]}

        def call(name, _skill, packet, _schema, _tokens):
            if name.endswith("-01"):
                return plan
            self.assertIn("2960/33", packet["prior_repairs"][-1]["protocol_error"])
            return {**plan, "action": "no_progress"}

        with TemporaryDirectory() as folder, patch.object(semantic, "check_brief",
                side_effect=ValueError("reported result disagrees; exact value is 2960/33")), \
                patch.object(semantic, "review") as reviewer:
            with self.assertRaises(Stop) as stopped:
                semantic.run(Path(folder), call, {}, {"requirements": []}, [],
                             previous={"brief": brief, "evidence": evidence})
            self.assertEqual(stopped.exception.status, "repeated_failure_without_progress")
            reviewer.assert_not_called()
            rendered = read(Path(folder) / "reconsideration-rejected-01.json")
            self.assertIn("2960/33", rendered["protocol_error"])

    def test_unchanged_brief_and_witness_do_not_repeat_the_same_review(self):
        brief = {"revision": 1, "content": {"conclusion": {"explanation": "The evidence leaves a gap."}}}
        evidence = {"passages": [], "sources": []}
        plan = {"action": "reconsider", "reason": "The gap is acknowledged.", "fields": [],
                "witnesses": [{"path": "/conclusion/explanation", "quote": "The evidence leaves a gap."}]}
        findings = [{"kind": "missing_evidence", "observation": "The requested relationship is still unsupported."}]

        def call(name, _skill, packet, _schema, _tokens):
            if name.endswith(("-01", "-02")):
                return plan
            self.assertIn("already declined", packet["prior_repairs"][-1]["protocol_error"])
            return {**plan, "action": "no_progress"}

        with TemporaryDirectory() as folder, patch.object(semantic, "check_brief"), \
                patch.object(semantic, "review", return_value=findings) as reviewer:
            with self.assertRaises(Stop):
                semantic.run(Path(folder), call, {}, {"requirements": []}, [],
                             previous={"brief": brief, "evidence": evidence})
            self.assertEqual(reviewer.call_count, 2)
