import unittest

from briefgen.contracts import check_literal_transfer


class LiteralTransferTests(unittest.TestCase):
    def test_invalid_fixed_operand_cannot_become_divisible(self):
        with self.assertRaisesRegex(ValueError, "fixed number"):
            check_literal_transfer("What if the year 2100 were divisible by 400?")
        with self.assertRaisesRegex(ValueError, "fixed number"):
            check_literal_transfer("What if 45 were not divisible by 5?")

    def test_valid_changed_cases(self):
        check_literal_transfer("What if the year 2400 were divisible by 400?")
        check_literal_transfer("What if the year were divisible by 400?")
        check_literal_transfer("What if the source were wider?")
