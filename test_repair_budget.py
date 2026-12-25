from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from briefgen.repair_budget import claim
from briefgen.semantic import run
from briefgen.workflow import prepare


class RepairBudgetTests(unittest.TestCase):
    def test_invalid_configuration_stops_before_model_or_ledger_access(self):
        with TemporaryDirectory() as root:
            ledger = Path(root) / "job.sqlite3"
            for limit in ("4", "-1", "unbounded"):
                with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": limit}):
                    with self.assertRaises(ValueError):
                        claim(ledger, "brief", "change", 2)
                    with self.assertRaises(ValueError):
                        run(Path(root), self.fail, {}, {}, [])
                    with self.assertRaises(ValueError):
                        prepare(SimpleNamespace(web=True))
                    self.assertFalse(ledger.exists())

    def test_reduced_limit_and_idempotence(self):
        with TemporaryDirectory() as root:
            ledger = Path(root) / "job.sqlite3"
            with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "1"}):
                self.assertEqual(claim(ledger, "first", "brief", 2), 1)
                self.assertIsNone(claim(ledger, "story", "return", 3))
                self.assertEqual(claim(ledger, "first", "brief", 2), 1)
            with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "0"}):
                self.assertIsNone(claim(Path(root) / "separate.sqlite3", "first", "brief", 2))

    def test_shared_budget_and_resume(self):
        with TemporaryDirectory() as root:
            ledger = Path(root) / "job.sqlite3"
            self.assertEqual(claim(ledger, "first", "brief", 2), 1)
            self.assertEqual(claim(ledger, "first", "storyboard", 2), 2)
            self.assertEqual(claim(ledger, "upstream", "return-to-brief", 2), 3)
            self.assertIsNone(claim(ledger, "upstream", "brief", 2))
            self.assertEqual(claim(ledger, "upstream", "return-to-brief", 2), 3)

    def test_concurrent_operations_do_not_exceed_budget(self):
        with TemporaryDirectory() as root, ThreadPoolExecutor(max_workers=6) as workers:
            ledger = Path(root) / "job.sqlite3"
            tickets = workers.map(lambda n: claim(ledger, "first", f"operation-{n // 2}", 2), range(12))
            seen = list(tickets)
            self.assertEqual(sorted(n for n in seen if n is not None), [1, 1, 2, 2, 3, 3])
