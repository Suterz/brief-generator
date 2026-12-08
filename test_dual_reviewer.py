from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.reviewer_v8 import review_bundle
from test_reviewer_v8 import review_fixture


class DualReviewerTests(TestCase):
    def test_two_independent_decisions_preserve_a_challenge_and_never_promote_uncertainty(self):
        for support_status, challenge_status, expected in (
            ("supported", "counterexample", "reject"),
            ("supported", "clear", "accept"),
            ("uncertain", "clear", "withhold"),
        ):
            with self.subTest(expected=expected), TemporaryDirectory() as out:
                brief, pack, request, _, _ = review_fixture()
                brief["content"]["conclusion"]["explanation"] = "The heavier lift necessarily uses more energy."
                pack["passages"][0]["quote"] = "Energy equals load times travel height."
                pack["passages"].append({"id": "d2", "quote": "A heavier lift at short travel uses less energy."})
                requests = []

                class Call:
                    identity = {"model": "test"}

                    def __call__(self, name, skill, packet, schema, tokens):
                        requests.append(packet)
                        challenge = name.endswith("-challenge")
                        rows = {}
                        for row in packet["claims"]:
                            loc = row["id"]
                            decisive = loc == "conclusion[0]"
                            status = challenge_status if challenge and decisive else "clear" if challenge else (
                                support_status if decisive else "supported")
                            rows[loc] = {"status": status, "evidence_ids": ["d1"],
                                         "reason": "A heavier load can travel a shorter distance."}
                            if challenge:
                                rows[loc]["gap_ids"] = []
                        return rows

                result = review_bundle(Path(out), Call(), request, {}, pack, brief, "test", profile="dual")
                self.assertEqual(len(requests), 2)
                self.assertEqual(requests[0], requests[1])
                self.assertNotIn("d2", requests[0]["authorized_excerpts"])
                self.assertEqual(result["decision"], expected)
                record = next(group["result"]["conclusion[0]"] for group in result["prose"]
                              if "conclusion[0]" in group["result"])
                self.assertEqual(record["support"]["status"], support_status)
                self.assertEqual(record["challenge"]["status"], challenge_status)
                self.assertEqual(record["decision"], expected)
