from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, save
from scripts import evaluate_brief_workflow as workflow


class BriefWorkflowEvaluationTests(TestCase):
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
