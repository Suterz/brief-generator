"""Check retirement using metadata and invented records only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import canonical, digest, read, save
from briefgen import educational_quality as policy
from scripts import research_benchmark_scope as scope
from scripts.research_holistic import messages_for
from scripts.research_q8_audit import audit_call
from scripts.research_q8_capture import body
from scripts.research_q8_comparison import score_one
from scripts.research_q8_inputs import COUNTS, CORE, MANIFEST, check_policy
from scripts.research_q8_protocol import DIRECT_STAGES
from scripts.research_q8_scoring import required


class ActiveResearchTests(TestCase):
    def test_legacy_comparisons_and_followups_refuse_retired_metadata_before_any_response(self):
        from scripts.compare_reviewer_runs import case_labels, run_summary
        from scripts.reparse_local_task_transfer import normalize
        from scripts.research_decomposition_retry import eligible
        from scripts.research_decomposition_sources import make_jobs
        from scripts.research_passage_objections import prepare
        from scripts.score_holistic_research import score

        with self.assertRaisesRegex(ValueError, "retired"):
            case_labels({"accepted": {policy.RETIRED_TOPIC: "unused"}, "flawed": {}}, ())
        self.assertEqual(len(case_labels(read(MANIFEST), ())), 33)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            prior = root / "history"
            prior.mkdir()
            ref = {"topic": "relabeled", "bundle_sha256": next(iter(policy.RETIRED_BUNDLES))}
            key = {"other": {"topic": "02"}, "renamed": ref}
            save(prior / "grading-key.json", key)
            save(root / "review-v8-renamed-accepted.json", ref)
            for function, args in ((score, (root, key, {})), (normalize, (root, {}, root / "output")),
                                   (run_summary, (root, {"renamed-accepted": "accept"})),
                                   (eligible, (prior,)), (make_jobs, (prior,)), (prepare, (prior,))):
                with self.subTest(function=function.__name__), self.assertRaisesRegex(ValueError, "retired"):
                    function(*args)
            self.assertFalse((root / "output").exists())

    def test_queue_requires_the_exact_retained_key_and_keeps_real_failures(self):
        from scripts import queue_q8_development as queue

        with TemporaryDirectory() as directory:
            root = Path(directory)
            combined = {}
            for panel, size in zip(queue.PANELS, (2, 8, 8), strict=True):
                folder = root / panel
                folder.mkdir()
                key = {str(n): {"expected": "accept"} for n in range(size)}
                combined.update({f"{panel}/{k}": v for k, v in key.items()})
                save(folder / "grading-key.json", key)
                save(folder / "final-results.json", {
                    name: {"disposition": "accept", "tasks": {"sample": {"verified": True}}} for name in key})
                save(folder / "repair-targets.json", {})
            self.assertIn("18-case", queue.check_gate(root)[0])
            with patch.dict(queue.PINS, matched=(None, digest(combined))):
                self.assertEqual(queue.check_gate(root), [])
                results = root / "history/final-results.json"
                rows = read(results)
                rows["0"]["disposition"] = "withhold"
                save(results, rows)
                self.assertIn("withhold", queue.check_gate(root)[0])
                results.unlink()
                save(root / "history/grading-key.json", {str(n): {"expected": "accept"} for n in range(4)})
                self.assertIn("found 20", queue.check_gate(root)[0])

    def test_manifest_is_the_exact_projection_including_repaired_positives(self):
        check_policy()
        prior = read(MANIFEST.with_name("reviewer-v8-cases-v2.json"))
        active = read(MANIFEST)
        self.assertEqual(active, {kind: {k: v for k, v in rows.items() if k != policy.RETIRED_TOPIC}
                                  for kind, rows in prior.items()})
        self.assertEqual(len(active["accepted"]), 29)
        self.assertEqual(tuple(active["flawed"]), CORE)
        for version in (1, 2):
            archived = read(MANIFEST.with_name(f"reviewer-v8-cases-v{version}.json"))
            for profile in ("educational", "strict"):
                with self.assertRaisesRegex(ValueError, "retired"):
                    policy.evaluation_policy(profile, archived)
        actions = policy.evaluation_policy("educational", active)
        self.assertEqual(actions["schema_version"], "EducationalQuality/1")
        self.assertEqual(set(actions["flawed"]), set(CORE))
        self.assertEqual([policy.expected_decision(actions, "flawed", k) for k in CORE],
                         ["reject", "reject", "reject", "repair"])
        self.assertEqual(policy.expected_decision(actions, "accepted", "15"), "accept")
        with self.assertRaises(ValueError):
            policy.evaluation_policy("educational", {**active, "flawed": {}})

    def test_scoring_and_replay_reject_aliases_before_lookup(self):
        for identity in policy.RETIRED_BUNDLES:
            ref = {"topic": "other", "bundle_sha256": identity, "expected": "accept"}
            self.assertFalse(policy.active_ref(ref))
            with self.assertRaisesRegex(ValueError, "retired"):
                required(ref)
            with self.assertRaisesRegex(ValueError, "retired"):
                scope.check_active_packet({"renamed": ref})
        with self.assertRaisesRegex(ValueError, "outside"):
            score_one("another-case", {}, {})
        dummy = {"role": "user", "content": "Placeholder for a blocked digest."}
        with patch.object(scope, "RETIRED_MESSAGES", {digest(dummy)}):
            with self.assertRaisesRegex(ValueError, "retired"):
                body([dummy])
            with self.assertRaisesRegex(ValueError, "retired"):
                audit_call(None, "renamed", {"messages": [dummy]}, {})

    def test_changed_views_and_wrapped_archive_requests_cannot_bypass_exclusion(self):
        question = "Sample question?"
        with patch.object(scope, "RETIRED_QUESTION", digest(question)):
            for packet in ({"original_request": {"question": question}}, {"teaching_question": question},
                           {"batch": [{"question": question, "result": "New wording."}]}):
                with self.assertRaisesRegex(ValueError, "retired"):
                    messages_for(packet)
                nested = {"original_skill_and_input": [{"role": "user", "content": canonical(packet).decode()}]}
                with self.assertRaisesRegex(ValueError, "retired"):
                    body([{"role": "user", "content": canonical(nested).decode()}])
            self.assertEqual(len(messages_for({"original_request": {"question": "Another question?"}})), 2)

    def test_matched_counts_and_fresh_qualification_are_separate(self):
        self.assertEqual(tuple(DIRECT_STAGES), ("applications", "first", "repeat", "matched", "development",
                                               "historical", "core"))
        self.assertEqual([COUNTS[suite][3] for suite, _, _ in list(DIRECT_STAGES.values())[1:]],
                         [8, 8, 58, 120, 111, 26])
        self.assertEqual(DIRECT_STAGES["repeat"], ("controls", 1437, True))
        self.assertEqual(DIRECT_STAGES["core"], ("core", 1437, True))
        self.assertTrue(Path(MANIFEST).is_file())
