from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis.integrated_plan import contrasts, restore, split
from briefgen.review_bundle import bind
from briefgen.reviewer_integrated import messages
from scripts.research_benchmark import make_bundle


class PlanTests(TestCase):
    def setUp(self):
        with TemporaryDirectory() as root:
            folder = Path(root) / "reading"
            bundle = make_bundle(folder, (
                "depth", "citation", "What depth did the class record?",
                "The gauge scale shows depth in millimeters.", "The signed log gives a depth of 12 mm.",
                "The class recorded a depth of 12 mm.", "The second entry supplies the reading."), False)
            self.rev = bind(bundle, folder / "retrieval")
        self.data = json.loads(messages(self.rev, packet_evidence=True)[1]["content"])

    def test_archive_only_planner_metadata(self):
        original = deepcopy(self.data)
        lesson, plan = split(self.data)
        self.assertEqual(self.data, original)
        self.assertEqual(restore(lesson, plan), original)
        self.assertNotIn("assignment", lesson)
        for row in lesson["complete_brief"]["facts"]:
            self.assertNotIn("requirements", row)
        self.assertEqual(lesson["complete_brief"]["facts"][1]["evidence_ids"], ["s1"])
        self.assertEqual(lesson["retained_excerpts"][1]["id"], "s2")
        self.assertEqual(lesson["complete_brief"]["conclusion"]["requires"], ["step-1"])
        self.assertEqual(lesson["locations"].keys(), self.rev.targets.keys())
        del plan["links"]["f2"]
        with self.assertRaisesRegex(ValueError, "fact IDs"):
            restore(lesson, plan)

    def test_question_in_scope_remains_visible(self):
        views = contrasts(self.rev, "What time did the class read the gauge?")
        self.assertEqual(views["original"]["lesson"], views["plan"]["lesson"])
        self.assertNotEqual(views["original"]["lesson"], views["caller"]["lesson"])
        for key in ("question", "audience", "objective", "prior"):
            candidate = deepcopy(self.data)
            candidate["original_request"][key] += " Extra detail."
            self.assertNotEqual(split(candidate)[0], split(self.data)[0])

    def test_do_not_hide_unresolved_clarification_or_corrupt_links(self):
        original = deepcopy(self.data)
        self.data["assignment"]["clarification"] = "Which gauge?"
        with self.assertRaisesRegex(ValueError, "clarification"):
            split(self.data)
        original["complete_brief"]["facts"][0]["requirements"] = ["unknown"]
        with self.assertRaisesRegex(ValueError, "unknown research question"):
            split(original)
