from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from briefgen.repair_budget import claim
from briefgen.workflow import Stop, repair_transfer_question


class LiteralTransferRepairTests(unittest.TestCase):
    def test_focused_repair_consumes_one_ticket_and_preserves_other_fields(self):
        packet = {"request": {"question": "Which century years get a leap day?", "material": []},
                  "passages": [{"id": "passage-1", "quote": "2400 is divisible by 400."}]}
        content = {
            "facts": [{"id": "rule", "proposition": "A century year divisible by 400 is a leap year.",
                       "evidence_ids": ["passage-1"]}],
            "derivations": [],
            "transfer": {"question": "What if the year 2100 were divisible by 400?", "answer": "It has a leap day.",
                         "reasoning": "It passes the test.", "fact_ids": ["rule"]},
        }
        fixed = {**content["transfer"], "question": "Does 2400 get a leap day?"}
        with TemporaryDirectory() as root:
            work = Path(root)
            ledger = work / "budget.sqlite"
            with patch.dict("os.environ", {"BRIEFGEN_VERIFY_LITERAL_TRANSFER": "1",
                                           "BRIEFGEN_REPAIR_LEDGER": str(ledger)}):
                call = Mock(return_value=fixed)
                repaired = repair_transfer_question(content, packet, call, 1, repair_dir=work)
                self.assertEqual(repaired, {**content, "transfer": fixed})
                self.assertIn("fixed number", call.call_args.args[2]["validation_failure"])
                self.assertEqual(claim(ledger, str(work.resolve()), "transfer", 1), 1)
                self.assertEqual(claim(ledger, "story", "author", 1), 2)
                self.assertEqual(claim(ledger, "story", "author", 2), 3)
                with self.assertRaisesRegex(Stop, "all three"):
                    repair_transfer_question(content, packet, call, 2, repair_dir=work)
                call.assert_called_once()
