from copy import deepcopy
from unittest import TestCase

from scripts.research_q8_comparison import TARGETS
from scripts.research_q8_selection import fresh, ranking, select


class SelectionTests(TestCase):
    def setUp(self):
        score = dict.fromkeys(("execution", "verified", "science", "grounded", "target_match"), 4)
        self.ab = {"summary": {arm: {**score, "sufficient": 2} for arm in "AB"}}
        self.c = {case.replace("/", ".") + ".applications": {
            "repair": "sufficient", "observations": [{"kind": "material", "replacements": ["Actual draft."]}]}
            for case in TARGETS}
        self.success = {"screen_passed": True}
        self.fail = {"screen_passed": False}

    def test_eligible_science_precedes_raw_drafts_then_simpler_representation(self):
        _, order = ranking(self.ab, self.success, self.success, self.c)
        self.assertEqual(order, ["A", "B", "C"])
        self.ab["summary"]["A"]["sufficient"] = 1
        _, order = ranking(self.ab, self.success, self.success, self.c)
        self.assertEqual(order, ["B", "C", "A"])
        self.ab["summary"]["B"]["science"] = 3
        _, order = ranking(self.ab, self.success, self.success, self.c)
        self.assertEqual(order, ["C", "A"])
        self.ab["summary"]["A"]["grounded"] = 3
        _, order = ranking(self.ab, self.success, self.fail, self.c)
        self.assertEqual(order, [])
        with self.assertRaisesRegex(ValueError, "no eligible"):
            select({"ranking": order}, "A", True, "A writer cannot repair the diagnosis.")

    def test_independent_gate_for_remaining_roles_and_order_reversals(self):
        for early, late in ((self.success, None), (self.fail, self.success), (self.fail, self.fail)):
            with self.assertRaisesRegex(ValueError, "extend C"):
                ranking(self.ab, early, late, self.c)
        _, order = ranking(self.ab, self.fail, None, self.c)
        self.assertEqual(order, ["A", "B"])

    def test_writer_policy_locked_before_clean_review(self):
        self.ab["summary"]["B"]["target_match"] = 3
        self.ab["summary"]["A"]["sufficient"] = 1
        rows, order = ranking(self.ab, self.fail, None, self.c)
        summary = {"ranking": order, "arms": rows}
        with self.assertRaisesRegex(ValueError, "writer policy"):
            select(summary, "A", False, "Sole editorial directions.")
        with self.assertRaisesRegex(ValueError, "no eligible"):
            select(summary, "B", True, "Wrong location.")
        choice = select(summary, "A", True, "One draft needs a learner-facing rewrite.")
        self.assertTrue(choice["write_single"])
        self.assertEqual(choice["comparison"]["ranking"], ["A"])

    def test_cannot_rank_a_missing_draft_as_sufficient(self):
        self.c["history.brief-07.applications"]["observations"][0].pop("replacements")
        rows, _ = ranking(self.ab, self.success, self.success, self.c)
        self.assertEqual(rows["C"]["sufficient"], 1)

    def test_identical_final_is_allowed_but_reused_execution_or_server_is_not(self):
        old = {"pid": 1, "boot": "host", "start": 2, "end": 5, "runtime_sha256": "old"}
        new = {**old, "pid": 2, "start": 6, "end": 8, "runtime_sha256": "new"}
        calls = [{"raw_id": "a", "response_sha256": "raw-1", "final_sha256": "same"},
                 {"raw_id": "b", "response_sha256": "raw-2", "final_sha256": "same"}]
        self.assertEqual(fresh([old], {"other"}, new, calls), {"a", "b"})
        for change in ({"pid": 1}, {"start": 4}, {"runtime_sha256": "old"}):
            with self.assertRaisesRegex(ValueError, "reused or overlapped"):
                fresh([old], set(), {**new, **change}, calls)
        for prior, responses in (({"a"}, calls), (set(), [calls[0], deepcopy(calls[0])])):
            with self.assertRaisesRegex(ValueError, "generation ID"):
                fresh([old], prior, new, responses)
