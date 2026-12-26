import json
from unittest import TestCase

from briefgen import reviewer_integrated as review
from test_integrated_reviewer import revision
from test_q8_resolution import LOC


class DetectionOnly(TestCase):
    def setUp(self):
        self.revision = revision()
        self.policy = {"lesson_first": True, "packet_evidence": True}
        self.answer = {"basis": "The measured reading contradicts the conclusion.",
                       "findings": [{"location": LOC, "reason": "The conclusion states a different reading."}],
                       "unresolved": []}

    def decide(self, answer, *, execution=True):
        result = review.decide(self.revision, json.dumps(answer), execution=execution,
                               packet_evidence=True, detection_only=True)
        self.assertNotIn("candidate", result)
        return result

    def test_same_full_input_without_drafting(self):
        baseline = review.messages(self.revision, **self.policy)
        restricted = review.messages(self.revision, **self.policy, detection_only=True)
        self.assertEqual(restricted[1], baseline[1])
        self.assertIn("Do not write replacement teaching text", restricted[0]["content"])
        result = self.decide(self.answer)
        self.assertEqual(result["decision"], "objections")
        item, = result["items"]
        self.assertEqual(item["submitted"], self.answer["findings"][0])
        self.assertTrue(item["valid"])
        self.assertEqual(item["target_sha256"], self.revision.targets[LOC].identity(LOC))
        self.assertEqual(self.decide(dict(self.answer, findings=[]))["decision"], "no_objections")

    def test_questions_and_incomplete_actions_never_clear_a_lesson(self):
        self.assertEqual(self.decide(dict(self.answer, unresolved=["Which reading?"]))["decision"], "withhold")
        self.assertEqual(self.decide(self.answer, execution=False)["decision"], "incomplete")
        item, = self.answer["findings"]
        for invalid in ([item, item], [dict(item, replacement="Read 21.")], [dict(item, reason=" ")],
                        [dict(item, location="not an address")]):
            with self.subTest(invalid=invalid):
                result = self.decide(dict(self.answer, findings=invalid))
                self.assertEqual(result["decision"], "incomplete")
                self.assertEqual([row["submitted"] for row in result["items"]], invalid)

    def test_challenge_cannot_confirm_an_objection_outside_its_candidates(self):
        result = review.decide(self.revision, json.dumps(self.answer), execution=True,
                               packet_evidence=True, detection_only=True, locations=["facts/f1"])
        item, = result["items"]
        self.assertFalse(item["valid"])
        self.assertEqual(item["submitted"], self.answer["findings"][0])
        self.assertEqual(result["decision"], "incomplete")
        self.assertNotIn("candidate", result)
