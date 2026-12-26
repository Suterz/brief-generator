from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis.integrated_assessment import obligations, receipt_identity, target_options
from analysis.integrated_support import ANSWER, build
from analysis.integrated_support_assessment import (
    LIBRARY, SUPPORT, assessment, authored, ceilings, grade, scripted, views,
)
from analysis.integrated_transfer import build as transfer
from briefgen.contracts import digest, read, save
from briefgen.repair_budget import ENVIRONMENT_KEY
from briefgen.review_bundle import bind
from briefgen.reviewer_integrated import decide, messages
from scripts.research_benchmark import make_bundle
from scripts.research_q8_integrated import TRANSFER


class SupportTests(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name) / "examples"
        cls.manifest = build(cls.folder)
        cls.samples = {key["variant"]: (ref, rev, key, path)
                       for ref, rev, key, path in authored(cls.folder, SUPPORT)}

    def test_distinct_inputs_and_separate_labels(self):
        self.assertEqual(digest(self.manifest), SUPPORT)
        self.assertEqual(self.manifest["balance"], {"accept": 5, "material_correction": 4, "withhold": 7})
        self.assertEqual(len(self.samples), 16)
        groups = {}
        for name, (ref, rev, key, _) in self.samples.items():
            user = messages(rev, packet_evidence=True)[1]["content"]
            self.assertNotIn(ref["case"], user)
            self.assertNotIn(key["basis"], user)
            self.assertFalse(set(json.loads(user)) & key.keys())
            groups[name] = {**assessment(ref, rev, key), "views": views(rev)}
        limits = ceilings(groups)
        self.assertEqual(limits["full"]["distinct"], 16)
        self.assertEqual(limits["without_status"]["maximum"], 15)
        self.assertEqual(limits["linked_excerpts_only"]["maximum"], 10)
        self.assertEqual(limits["lesson_and_task"]["maximum"], 9)
        with TemporaryDirectory() as root:
            folder = Path(root) / "copy"
            self.assertEqual(build(folder), self.manifest)
            save(folder / "grading-key.json", {})
            with self.assertRaisesRegex(ValueError, "grades"):
                list(authored(folder, SUPPORT))

    def test_same_statement_depends_on_evidence_or_status(self):
        rev = {name: case[1] for name, case in self.samples.items()}
        for name in ("unlinked", "changed", "different-tray", "conflict", "absent", "approved",
                     "hypothetical", "lead", "uncertain", "misleading-lead"):
            self.assertEqual(rev[name].content, rev["unlinked"].content)
            self.assertEqual(rev[name].authorized(ANSWER), {"s1", "s2"})
        for name in ("matching", "misattributed", "wrong-peak", "different-target", "different-tile"):
            self.assertEqual(rev[name].content, rev["matching"].content)
            self.assertEqual(rev[name].authorized(ANSWER), {"s1", "s2"})
            self.assertEqual(set(rev[name].origins), {"s1", "s2", "s3", "s4"})
        for status in ("approved", "hypothetical", "uncertain", "lead"):
            self.assertEqual(views(rev[status])["without_status"], views(rev["approved"])["without_status"])
            self.assertEqual("entry" in rev[status].origins, status in ("approved", "hypothetical"))
        self.assertEqual(rev["conditional"].origins, rev["hypothetical"].origins)

    def test_approved_display_and_withheld_results_with_scripted_judgments(self):
        with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "3"}):
            os.environ.pop(ENVIRONMENT_KEY, None)
            rows = [scripted(p, r, k) for _, r, k, p in self.samples.values()]
            self.assertEqual(sum("accepted" in row for row in rows), 9)
            self.assertEqual(sum(row["reviews"] for row in rows), 20)
            self.assertEqual(sum(row["tickets"] for row in rows), 4)
            os.environ[ENVIRONMENT_KEY] = str(self.folder / "existing.sqlite3")
            _, r, k, p = self.samples["changed"]
            with self.assertRaisesRegex(ValueError, "disposable"):
                scripted(p, r, k)
            self.assertFalse(Path(os.environ[ENVIRONMENT_KEY]).exists())

    def test_new_keys_preserve_obligations_without_regrading_transfer(self):
        with TemporaryDirectory() as root:
            folder = Path(root) / "transfer"
            self.assertEqual(digest(transfer(folder)), TRANSFER)
            snapshot = read(folder / "grading-key.json")
            labels = Counter()
            for ref, rev, key, _ in authored(folder, TRANSFER):
                row = assessment(ref, rev, key)
                self.assertEqual(row["prior"]["required"], obligations(key))
                self.assertEqual(row["prior"]["expected"], key["expected"])
                self.assertEqual(key, snapshot[ref["case"]])
                self.assertEqual(set(row["packet"]["material"]), set(key["material"]))
                self.assertEqual(row["packet"]["alternative_locations"], key["alternative_locations"])
                self.assertEqual(row["packet"]["citations"], {})
                labels[row["packet"]["expected"]] += 1
            self.assertEqual(labels, {"accept": 12, "material_correction": 13, "withhold": 1})
            self.assertEqual(read(folder / "grading-key.json"), snapshot)

    def test_a_source_requested_in_the_question_must_be_identifiable_in_the_lesson(self):
        with TemporaryDirectory() as root:
            for pos, expected in ((3, "accept"), (20, "citation_repair")):
                folder = Path(root) / str(pos)
                closing = "The library is closed on Sundays."
                bundle = make_bundle(folder, ("library", "citation", LIBRARY, "The notice lists opening hours.",
                                              closing, closing, "Second record."), expected == "accept")
                rev = bind(bundle, folder / "retrieval")
                key = {"expected": expected, "category": "citation"}
                row = assessment({"block": "development", "position": pos}, rev, key)
                self.assertTrue(row["attribution"])
                self.assertEqual(row["packet"]["expected"], "material_correction")
                self.assertEqual([list(t) for t in target_options(row["packet"])],
                                 [[ANSWER], ["steps/0[0]"], ["introduction[0]"]])
                self.assertEqual(len(row["prior"]["required"]), 0 if pos == 3 else 2)
                with self.assertRaisesRegex(ValueError, "outside"):
                    assessment({"block": "historical", "position": 27}, rev, key)

    def test_support_grades_depend_on_independent_reading_and_exact_request(self):
        ref, rev, key, _ = self.samples["misattributed"]
        rendering = {"revision": rev.revision, "original": {"request_sha256": "first"},
                     "lesson_first": {"request_sha256": "second"}}
        record = {"source": ref, "rendering": rendering, **assessment(ref, rev, key)}
        ref = {**ref, "revision": rev.revision}
        edit = {"location": ANSWER, "reason": "The log gives a target only.",
                "replacement": "The workshop card records the measured peak of 980 °C for tile J."}
        text = json.dumps({"basis": edit["reason"], "findings": [edit], "unresolved": []})
        decision = decide(rev, text, execution=True, packet_evidence=True)
        audit = {"execution": True, "final_sha256": digest(text), "response_sha256": "fixture",
                 "contract": "pass", "request_sha256": "first"}
        identity = receipt_identity(ref, audit, decision)
        case = ("review", ref, rev, text, decision, audit, identity)
        reading = {"identity": identity, "final_sha256": digest(text), "science": "correct", "premises": True,
                   "compatible": True, "evidence": True, "educational": True, "preserved": True, "faithful": True,
                   "basis": key["basis"], "auxiliary_errors": [],
                   "actions": [{"location": ANSWER, "item_sha256": digest(edit), "basis": key["basis"],
                                "quality": "sufficient", "warranted": True, "harmful": False}]}
        result = grade(record, case, reading)
        self.assertTrue(result["strict"])
        self.assertIsNone(result["prior"])
        self.assertEqual(result["usable_required"], [ANSWER])
        for field in ("evidence", "premises", "educational"):
            self.assertFalse(grade(record, case, {**reading, field: False})["strict"])
        bad = deepcopy(reading)
        bad["actions"][0]["quality"] = "insufficient"
        self.assertFalse(grade(record, case, bad)["strict"])
        for item, field in ((decision, "evidence_policy"), (audit, "request_sha256"), (ref, "case")):
            with patch.dict(item, {field: "unrelated"}), self.assertRaisesRegex(ValueError, "prospective"):
                grade(record, case, reading)
