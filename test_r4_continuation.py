from pathlib import Path
import os
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis.r4_continuation_results import combine
from briefgen.contracts import canonical
from briefgen.review_bundle import bind
from briefgen.reviewer_integrated import decide
from scripts.research_benchmark import make_bundle
from scripts.research_q8_educational import request_for
from scripts.research_q8_r4_continuation import next_revision, run, seal, trajectory


class R4ContinuationTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "3"})
        env.start()
        self.addCleanup(env.stop)
        source = self.root / "input"
        bundle = make_bundle(source, ("scale", "fact", "Which reading was recorded?",
                                      "The scale was checked.", "The reading was 50.",
                                      "The reading was 40.", "The record gives 50."), False)
        self.original = bind(bundle, source / "retrieval", packet_evidence=True)
        first = self.answer(self.original, "The reading was 48.")
        self.revision = next_revision(self.original, first)
        self.state = self.root / "case"

    @staticmethod
    def answer(revision, replacement=None, *, execution=True, unresolved=()):
        findings = [] if replacement is None else [{
            "location": "conclusion[0]", "reason": "Use the stated reading.", "replacement": replacement,
        }]
        final = canonical({"basis": "The record gives the reading.", "findings": findings,
                           "unresolved": list(unresolved)}).decode()
        return decide(revision, final, execution=execution, packet_evidence=True)

    def test_last_ticket_is_followed_by_fresh_whole_brief_review(self):
        expected = iter(["The reading was 48.", "The reading was 49.", "The reading was 50."])
        output = iter(["The reading was 49.", "The reading was 50.", None])

        def review(name, revision):
            packet = request_for(revision, 4)["messages"][1]["content"]
            self.assertIn(next(expected), packet)
            self.assertIn("The scale was checked.", packet)
            self.assertNotIn("Use the stated reading.", packet)
            self.assertNotIn(name, packet)
            return self.answer(revision, next(output)), {}

        result = trajectory(self.state, 2, self.original.revision, self.revision, review, write=True)
        self.assertEqual(result["status"], "accept")
        self.assertEqual(result["repairs"], 3)
        self.assertEqual([row.get("ticket") for row in result["reviews"]], [2, 3, None])

    def test_interrupted_after_ticket_reuses_the_ticket_without_a_new_settled_review(self):
        calls = {}

        def first(name, revision):
            if name.endswith("-03"):
                raise RuntimeError("interrupted before next reservation")
            entry = self.answer(revision, "The reading was 50."), {}
            calls[name] = entry
            return entry

        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            trajectory(self.state, 2, self.original.revision, self.revision, first, write=True)

        def replay(name, revision):
            return calls[name] if name in calls else (self.answer(revision), {})

        resumed = trajectory(self.state, 2, self.original.revision, self.revision, replay, write=True)
        self.assertEqual(resumed["status"], "accept")
        self.assertEqual(resumed["repairs"], 2)
        self.assertEqual(resumed, trajectory(self.state, 2, self.original.revision, self.revision, replay, write=False))

    def test_fourth_correction_is_not_applied(self):
        changes = iter(["The reading was 49.", "The reading was 50.", "The reading was 51."])
        result = trajectory(self.state, 2, self.original.revision, self.revision,
                            lambda _, rev: (self.answer(rev, next(changes)), {}), write=True)
        self.assertEqual(result["status"], "resource_limit_reached")
        self.assertEqual(result["repairs"], 3)
        self.assertNotIn("candidate", result["reviews"][-1])

    def test_cycle_to_original_is_blocked(self):
        result = trajectory(self.state, 2, self.original.revision, self.revision,
                            lambda _, rev: (self.answer(rev, "The reading was 40."), {}), write=True)
        self.assertEqual(result["status"], "repeated_revision")
        self.assertEqual(result["repairs"], 1)

    def test_unscorable_clearance_and_evidence_gap_block_acceptance(self):
        for name, expectation, options in (("unscorable", "incomplete", {"execution": False}),
                                           ("gap", "withhold", {"unresolved": ["What was the reading?"]})):
            result = trajectory(self.root / name, 2, self.original.revision, self.revision,
                                lambda _, rev: (self.answer(rev, **options), {}), write=True)
            self.assertEqual(result["status"], expectation)
            self.assertEqual(result["repairs"], 1)

    def test_fresh_rounds_start_at_original_and_review_after_third_repair(self):
        changes = iter(["The reading was 48.", "The reading was 49.", "The reading was 50.", None])
        seen = []

        def review(label, revision):
            seen.append((label, revision.revision))
            return self.answer(revision, next(changes)), {}

        original = self.original.revision
        result = trajectory(self.state, 2, original, self.original, review, write=True, fresh=True)
        self.assertEqual(seen[0], ("case-02-review-01", original))
        self.assertEqual(len({revision for _, revision in seen}), 4)
        self.assertEqual([row.get("ticket") for row in result["reviews"]], [1, 2, 3, None])
        self.assertEqual(result["status"], "accept")

    def test_fresh_review_accepts_original_without_ticket_and_changes_only_seed(self):
        request = request_for(self.original, 4)
        self.assertEqual(request_for(self.original, 4, seed=2437), {**request, "seed": 2437})
        result = trajectory(self.state, 2, self.original.revision, self.original,
                            lambda _, rev: (self.answer(rev), {}), write=True, fresh=True)
        self.assertEqual(result["repairs"], 0)
        self.assertFalse((self.state / "repair.sqlite3").exists())

    def test_interrupted_reservation_cannot_dispatch_again(self):
        worker = self.root / "q8-1214-r4-folding-sample"
        worker.mkdir()
        with patch("scripts.research_q8_r4_continuation.subprocess.check_output", return_value=""), \
                patch("scripts.research_q8_r4_continuation.one_review", side_effect=RuntimeError("interrupted")) as call:
            args = (self.root, worker, "folding", "pin", {2: (self.original.revision, self.revision)}, set(), None)
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                run(*args, live=True)
            with self.assertRaisesRegex(ValueError, "reservation retained"):
                run(*args, live=True)
            self.assertEqual(call.call_count, 1)

    def test_record_cannot_be_replaced(self):
        file = self.root / "receipt.json"
        seal(file, {"original": True})
        seal(file, {"original": True})
        with self.assertRaisesRegex(ValueError, "changed continuation record"):
            seal(file, {"original": False})

    def test_partial_report_preserves_archived_and_undispatched_denominators(self):
        initial = {"cases": {
            "review-001": {"archive_disposition": "material_correction", "candidate": "one"},
            "review-002": {"archive_disposition": "material_correction", "candidate": "two"},
            "review-003": {"archive_disposition": "accept", "archive_revision": "three"},
        }}
        outcome = {"cases": {"review-002": {"status": "withhold", "revision": "two", "reviews": []}}}
        result = combine(initial, [outcome])
        self.assertEqual({label: row["status"] for label, row in result["cases"].items()},
                         {"review-001": "undispatched", "review-002": "withhold", "review-003": "accept"})
        self.assertFalse(result["release"])
