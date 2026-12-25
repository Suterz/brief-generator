"""The historical stop consumes one position without a submission, an ID or a new dispatch."""
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from analysis import diagnostic_continuation as recovery
from briefgen.contracts import digest
from scripts import research_q8_diagnostic_baseline as base
from scripts import research_q8_direct as direct
from scripts.research_q8_capture import body
from test_q8_resolution import fixture


class InterruptionTests(TestCase):
    def test_absent_or_unrelated_worker_is_never_recovered(self):
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "incident archive"):
                recovery.incident(Path(root))

    def test_a_different_or_nonterminal_hazard_cannot_be_explained_by_the_incident(self):
        start = {"pid": 109, "epoch": 1, "free_bytes": 20 * 2**30, "MemAvailable": 10 * 2**20, "SwapFree": 2**22,
                 "oom_kill": 0, "temperature_c": 45, "total_mib": 24564, "used_mib": 23876, "hazard": None}
        cancel = {**start, "epoch": 2, "VmSwap": 2**20 + 1, "hazard": "excess swap"}
        recovery.verify_stop([start, cancel], 109)
        for changes in ({"VmSwap": 2**20}, {"pid": 75}, {"epoch": 0}, {"hazard": None}, {"oom_kill": 1}):
            with self.assertRaises(ValueError):
                recovery.verify_stop([start, {**cancel, **changes}], 109)
        with self.assertRaises(ValueError):
            recovery.verify_stop([start, cancel, {**cancel, "epoch": 3}], 109)

    def test_failure_is_unscorable_and_only_the_unattempted_tail_can_dispatch(self):
        user = fixture()[0]
        jobs, _ = direct.jobs_for({"sample": user})
        job = jobs["sample.recorded_facts"]
        request = body(job["input"], schema=job["schema"])
        audit = {"execution": False, "response_sha256": None, "status": "interrupted",
                 "request_sha256": digest(request)}
        budget = base.Budget("pin", primary=37)
        charge = {"attempt": {"before": asdict(budget), "kind": "primary"}, "wall_seconds": 200,
                  "prompt_tokens": 0, "generated_tokens": 0, "reasoning_tokens": 0, "audit": audit}
        budget.settle(charge)
        with self.assertRaisesRegex(ValueError, "budget"):
            budget.settle(charge)
        self.assertEqual((budget.primary, budget.model_seconds), (38, 200))
        prefix = {str(i): {} for i in range(37)}
        block = SimpleNamespace(calls={**prefix, recovery.STOP: audit}, config={"seed": 437},
                                campaign=SimpleNamespace(budget=budget, ids=set()))
        tx = recovery.FirstAttempts(block)
        tx.calls = prefix.copy()
        with patch.object(base, "capture") as dispatch:
            with self.assertRaisesRegex(ValueError, "substitute"):
                tx.invoke(recovery.STOP, job["input"])
            status, text = tx.invoke(recovery.STOP, job["input"], job["schema"])
            self.assertEqual(direct.parse(job, "recorded_facts", status, text),
                             {"status": "interrupted", "verified": False, "findings": []})
            with self.assertRaisesRegex(ValueError, "redispatch"):
                tx.invoke(recovery.STOP, job["input"], job["schema"])
            following = jobs["sample.explanations"]
            with self.assertRaisesRegex(base.Pending, recovery.NEXT):
                tx.invoke(recovery.NEXT, following["input"], following["schema"])
            dispatch.assert_not_called()
        self.assertEqual(tx.budget, budget)
