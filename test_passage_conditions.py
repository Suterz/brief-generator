import unittest

from briefgen.workflow import candidate_passages


class PassageConditionTests(unittest.TestCase):
    def test_source_fragments_keep_the_rule_and_exception_together(self):
        text = ("Gregorian leap year rule\n"
                "The year\nmust be evenly divisible by 4;\n"
                "If the year can also be evenly divided by\n100\n, it is not a leap year;\n"
                "unless...\nThe year is also evenly divisible by\n400\n. Then it\nis\na leap year.\n")
        assignment = {"searches": ["Gregorian leap year rule"], "requirements": []}
        existing = candidate_passages(text, assignment, diversify=True)
        updated = candidate_passages(text, assignment, diversify=True, preserve_conditions=True)
        self.assertFalse(any("divisible by 4;" in row["quote"] and "\n400\n" in row["quote"] for row in existing))
        full = next(row for row in updated if "divisible by 4;" in row["quote"] and "\n400\n" in row["quote"])
        self.assertTrue(text[full["offset"]:].startswith(full["quote"]))

    def test_text_without_a_condition_keeps_the_same_candidates(self):
        text = "Average speed is the distance traveled divided by elapsed time during the trip."
        assignment = {"searches": ["average speed"], "requirements": []}
        ordinary = candidate_passages(text, assignment)
        self.assertTrue(ordinary)
        self.assertEqual(candidate_passages(text, assignment, preserve_conditions=True), ordinary)
