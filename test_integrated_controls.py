from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis.integrated_controls import adjustments, publish, verify_adjustments
from briefgen.contracts import digest, save
from briefgen.review_revision import Revision
from test_integrated_reviewer import LOC, action, attach, rebuild, review, revision


def changed(rev, *items):
    return Revision(review(rev, *items)["candidate"]["packet"])


class ControlTests(TestCase):
    def test_evidence_follows_native_owner_or_just_one_claim(self):
        rev = revision(True)
        local = [attach(LOC)]
        copy = changed(rev, *local)
        self.assertEqual(verify_adjustments(rev, copy, local), {LOC: ["s2"]})
        self.assertIn(LOC, copy.local)
        both = [attach("facts/f2"), *local]
        copy = changed(rev, *both)
        self.assertFalse(copy.local)
        self.assertEqual(verify_adjustments(rev, copy, both), {
            "facts/f2": ["s2"], "scopes/f2": ["s2"], LOC: ["s2"]})
        with self.assertRaisesRegex(ValueError, "evidence delta"):
            verify_adjustments(rev, copy, both[:1])
        with self.assertRaisesRegex(ValueError, "outside"):
            verify_adjustments(rev, copy, local)

    def test_updated_definition_and_unchanged_neighbors(self):
        packet = revision().packet
        packet["complete_brief"]["terms"] = [{"term": "reading", "definition": "An estimate.",
                                              "first_step": "intro", "fact_ids": ["f1"]}]
        rev = rebuild(packet)
        actions = [action("terms/0", replacement="A reported measurement."),
                   action(replacement="We used a scale. It read 50.")]
        copy = changed(rev, *actions)
        self.assertEqual(verify_adjustments(rev, copy, actions), {})
        damaged = deepcopy(copy.packet)
        damaged["complete_brief"]["introduction"]["explanation"] = "New introduction."
        with self.assertRaisesRegex(ValueError, "outside"):
            verify_adjustments(rev, rebuild(damaged), actions)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify_adjustments(rev, copy, actions * 2)
        with self.assertRaisesRegex(ValueError, "no adjudication"):
            adjustments(10, rev)

    def test_publication_cannot_overwrite_a_reading_or_change_a_parent(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "controls"
            packet = revision().packet
            data = {"packets.json": {"example": packet}, "changes.json": {},
                    "grading-key.json": {"example": {"expected": "accept"}}}
            manifest = publish(root, data, verify=False)
            self.assertEqual(manifest, publish(root, data, verify=True))
            self.assertEqual(manifest["model_calls"], 0)
            self.assertEqual(manifest["qualification_credit"], 0)
            with self.assertRaises(FileExistsError):
                publish(root, data, verify=False)
            save(root / "changes.json", {"example": {"parent": digest(packet)}})
            with self.assertRaisesRegex(ValueError, "history changed"):
                publish(root, data, verify=True)
