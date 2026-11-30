import unittest

from briefgen.workflow import remove_invented_exclusions


class AssignmentScopeTests(unittest.TestCase):
    def test_strips_only_the_invented_exclusion(self):
        request = {"question": "Which century years get a February 29?", "objective": "Explain the exception.",
                   "scope": []}
        assignment = {"requirements": [{"id": "a", "question": "Why does this century year skip February 29 "
                                                               "without mentioning the 400-year rule?"}]}
        repaired = remove_invented_exclusions(request, assignment)
        self.assertEqual(repaired["requirements"][0]["question"], "Why does this century year skip February 29?")
        scoped = {**request, "scope": ["Use a calendar demonstration without mentioning the 400-year rule."]}
        self.assertEqual(remove_invented_exclusions(scoped, assignment), assignment)
        affirmative = {**request, "objective": "Explain the 400-year rule without an anecdote."}
        self.assertEqual(remove_invented_exclusions(affirmative, assignment), repaired)
