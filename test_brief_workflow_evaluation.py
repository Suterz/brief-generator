from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read, save
from briefgen.reviewer_dual import claim_rows
from scripts import evaluate_brief_workflow as workflow
from scripts.validate_brief_workflow import freeze_fixture, verify_full_run


class BriefWorkflowEvaluationTests(TestCase):
    def test_unseen_fixture_adapter_preserves_claim_citations_and_unverified_context(self):
        fixture = {"target_claim": "The latch was armed.", "stipulated_assumptions": [],
                   "unverified_context_only": ["An unchecked note says it was armed."],
                   "evidence": [{"id": "s1", "quote": "The latch was inspected."},
                                {"id": "s2", "quote": "The latch was armed."}],
                   "authorized_evidence_ids": ["s1"]}
        with TemporaryDirectory() as location:
            root = Path(location) / "fixture"
            freeze_fixture(root, fixture)
            bundle = read(root / "bundle.json")
            rows, texts, _ = claim_rows(bundle["evidence"], bundle["brief"], educational=True)
            fact = rows[0]
            self.assertEqual(fact["text"], fixture["target_claim"])
            self.assertEqual(fact["authorized"], ["s1"])
            self.assertEqual(texts["s2"], fixture["evidence"][1]["quote"])
            self.assertNotIn("lead-1", texts)
            self.assertIn(fixture["unverified_context_only"][0], bundle["request"]["question"])

    def test_focused_success_cannot_open_sealed_validation(self):
        with TemporaryDirectory() as location:
            root = Path(location)
            save(root / "config.json", {})
            save(root / "summary.json", {"complete": True, "passed": True})
            with self.assertRaisesRegex(ValueError, "passing full autonomous workflow"):
                verify_full_run(root, {"accepted": {"01": "some-path"}, "flawed": {}}, {})

    def test_audit_witness_ids_resolve_to_original_offsets_and_are_claim_local(self):
        sources = {"s1": " ".join(f"word{i}" for i in range(90)), "s2": "Other source."}
        fragments = workflow.source_fragments(sources)
        self.assertGreater(len(fragments), len(sources))
        for part in fragments.values():
            self.assertEqual(part["quote"], sources[part["span"]][part["start"]:part["end"]])
        schema = workflow.audit_schema([{"id": "claim", "authorized": ["s1"]}], fragments, ["s3"])
        fields = schema["claim"]["properties"]
        self.assertEqual(fields["anchors"]["items"]["enum"], ("s1:1", "s1:2"))
        self.assertEqual(fields["uncited_sources"]["items"]["enum"], ("s3",))

    def test_retry_selects_final_failures_without_rerunning_accepted_pairs_or_initial_disagreements(self):
        cases = [
            ("01-flawed", "flawed/01", "reject"), ("01-accepted", "accepted/01", "accept"),
            ("05-flawed", "flawed/05", "reject"), ("08-accepted", "accepted/08", "accept"),
            ("28-flawed", "flawed/28", "repair"),
        ]
        config = {"schema_version": "AutonomousBriefEvaluation/1", "benchmarks_sha256": "v2",
                  "evaluation_policy_sha256": "policy", "cases": [item[0] for item in cases[:4]]}
        correct = {"released": True, "final_assessment": "correct", "final_clarity": "clear"}
        report = {"config_sha256": digest(config), "cases": {
            "01-flawed": {**correct, "final_assessment": "material_defect"},
            "01-accepted": {**correct, "initial_decision": "reject"},
            "05-flawed": {**correct, "released": False},
        }}
        with TemporaryDirectory() as location:
            root = Path(location)
            save(root / "config.json", config)
            save(root / "summary.json", report)
            selected, source = workflow.pending_cases(root, cases, "v2", "policy")
            self.assertEqual([row[0] for row in selected], ["01-flawed", "05-flawed", "08-accepted"])
            self.assertEqual(source, digest(report))
            with self.assertRaisesRegex(ValueError, "frozen benchmark"):
                workflow.pending_cases(root, cases, "v1", "policy")

    def test_unchanged_frozen_flaw_stays_a_false_release_even_if_auditor_misses_it(self):
        outcome = self.exercise(initial="accept", expected="reject")
        self.assertEqual(outcome["blind_audit"], "correct")
        self.assertEqual(outcome["final_assessment"], "material_defect")
        self.assertEqual(workflow.metrics([outcome])["material_false_releases"], 1)

    def test_repair_must_get_fresh_acceptance_and_blind_audit(self):
        outcome = self.exercise(initial="reject", expected="reject")
        self.assertEqual([row["decision"] for row in outcome["revisions"]], ["reject", "accept"])
        self.assertEqual(outcome["final_assessment"], "correct")
        self.assertEqual(workflow.metrics([outcome])["verified_repairs"], 1)

    def exercise(self, initial, expected):
        original = {"brief": {"content": {"answer": "The original."}},
                    "request": {}, "assignment": {}, "evidence": {"span": "Original evidence."}}
        repaired = {**original, "brief": {"content": {"answer": "The revision."}}}
        findings = [{"observation": "Missing condition.", "correction": "Supply the condition."}]
        worker = SimpleNamespace(identity={"model": "test"})

        def isolate(call, path):
            path.mkdir(exist_ok=True)
            return worker

        def audit(call, bundle):
            self.assertEqual(bundle, original if initial == "accept" else repaired)
            return {"decision": "correct", "clarity": {"status": "clear"}, "bundle_sha256": digest(bundle)}

        def repair(out, call, request, assignment, feedback, *, previous, candidate_reviewer, frozen_research):
            self.assertTrue(frozen_research)
            self.assertEqual(feedback, findings)
            self.assertEqual(previous, original)
            self.assertEqual(candidate_reviewer(out, call, {}, repaired["brief"], "02"), [])
            return repaired

        with TemporaryDirectory() as location:
            root = Path(location)
            source = root / "source"
            (source / "retrieval").mkdir(parents=True)
            save(source / "bundle.json", original)
            reviews = [{"decision": initial, "findings": findings if initial == "reject" else []},
                       {"decision": "accept", "findings": []}]
            with patch.multiple(workflow, isolated=isolate, blind_audit=audit,
                                check_brief=lambda *a, **k: None, verify_snapshots=lambda *a: None), \
                    patch.object(workflow, "review_bundle", side_effect=reviews), \
                    patch.object(workflow, "repair_count", return_value=int(initial == "reject")), \
                    patch.object(workflow.semantic, "run", side_effect=repair):
                return workflow.run_case(worker, root / "result", source, expected)
