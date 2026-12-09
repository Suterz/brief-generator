from copy import deepcopy
from unittest import TestCase

from briefgen.contracts import digest
from scripts.research_repair_guard import bind_target, citation_postcondition


class RepairGuardResearchTests(TestCase):
    def test_stable_fact_id_is_not_an_array_offset_and_rejects_stale_finding(self):
        brief = {"content": {"facts": [{"id": "f4", "proposition": "Original"},
                                       {"id": "f2", "proposition": "Unrelated"}]}}
        target = {"brief_sha256": digest(brief), "owner": "facts", "id": "f4",
                  "field": "proposition", "before_sha256": digest("Original")}
        self.assertEqual(bind_target(brief, target), "/facts/0/proposition")
        brief["content"]["facts"].reverse()
        with self.assertRaisesRegex(ValueError, "different brief revision"):
            bind_target(brief, target)

    def test_citation_repair_requires_the_binding_and_preserves_wording(self):
        before = {"request": {}, "evidence": {"passages": [{"id": "s2", "quote": "A supported result."}]},
                  "brief": {"content": {"facts": [{"id": "f4", "proposition": "A result.", "evidence_ids": ["s1"]}]}}}
        target = {"brief_sha256": digest(before["brief"]), "owner": "facts", "id": "f4",
                  "field": "evidence_ids", "before_sha256": digest(["s1"])}
        after = deepcopy(before)
        fact = after["brief"]["content"]["facts"][0]
        fact["proposition"] = "The supporting passage is not cited."
        with self.assertRaisesRegex(ValueError, "not appended"):
            citation_postcondition(before, after, target, "s2", "A supported result.")
        fact["evidence_ids"].append("s2")
        with self.assertRaisesRegex(ValueError, "another field"):
            citation_postcondition(before, after, target, "s2", "A supported result.")
        fact["proposition"] = "A result."
        self.assertEqual(citation_postcondition(before, after, target, "s2", "A supported result."),
                         "/facts/0/evidence_ids")
