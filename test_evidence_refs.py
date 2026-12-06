import unittest

from briefgen.evidence_refs import quote_key, resolve_quote


class EvidenceReferenceTests(unittest.TestCase):
    def test_distinguishes_variables_operators_and_quantities(self):
        for left, right in (
            ("M y / I", "M z / I"), ("M y / I", "M y * I"),
            ("1 + 2 = 3", "1 - 2 = 3"), ("I", "i"), ("-1", "1"),
            ("1.2 m", "1.3 m"), ("500 m", "500 mm"), ("2 < 3", "2 > 3"),
        ):
            with self.subTest(left=left, right=right):
                self.assertNotEqual(quote_key(left), quote_key(right))
                self.assertIsNone(resolve_quote(left, right))

    def test_resolves_original_offsets_and_refuses_ambiguous_or_empty_quotes(self):
        source = "A value of −2 m is reported."
        start, end = resolve_quote(source, "-2 m")
        self.assertEqual(source[start:end], "−2 m")
        self.assertIsNone(resolve_quote("The width is 2. The depth is 2.", "is 2"))
        self.assertIsNone(resolve_quote("Some text", "..."))
        self.assertIsNone(resolve_quote("Some text", ""))
