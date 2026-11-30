import unittest

from briefgen.workflow import reject_editorial_echo


class OwnerRepairEchoTests(unittest.TestCase):
    def test_instructions_cannot_be_returned_as_lesson_text(self):
        findings = [{"location": "transfer/question",
                     "observation": "Use the published calm marking.",
                     "correction": "Ask the reader to compare two station symbols."}]
        with self.assertRaisesRegex(ValueError, "editorial instruction"):
            reject_editorial_echo([{"id": "transfer/question", "explanation": "Use the published CALM marking"}],
                                  findings)
        reject_editorial_echo([{"id": "transfer/question",
                                "explanation": "How does a calm circle differ from a barb pointing east?"}], findings)
