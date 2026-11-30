from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.repair_budget import claim


class RepairBudgetTests(unittest.TestCase):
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
