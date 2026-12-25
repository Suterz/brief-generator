import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis.integrated_assessment import exact_copy, target_options
from analysis.integrated_transfer import build
from briefgen.contracts import digest, read, save
from briefgen.review_bundle import bind
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import messages
from scripts.research_q8_integrated import PANELS, TRANSFER, authored
from test_integrated_reviewer import action, review


class TransferTests(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.manifest = build(cls.root / "a")
        cls.packets = read(cls.root / "a/packets.json")
        cls.keys = read(cls.root / "a/grading-key.json")
        cls.names = {(row["subject"], row["variant"]): label for label, row in cls.keys.items()}

    def take(self, subject, variant):
        return Revision(self.packets[self.names[subject, variant]])

    def test_reproducible_unsealed_inputs(self):
        self.assertEqual(build(self.root / "b"), self.manifest)
        self.assertEqual(self.manifest["inputs"], digest(self.packets))
        self.assertEqual(self.manifest["keys"], digest(self.keys))
        self.assertTrue(self.manifest["unsealed"])
        self.assertEqual(self.manifest["qualification_credit"], 0)
        self.assertEqual(self.manifest["balance"], {"accept": 11, "material_correction": 11,
                                                    "citation_repair": 1, "mixed_correction": 2, "withhold": 1})
        self.assertEqual(len(self.names), 26)
        for name, key in self.keys.items():
            folder = self.root / "a/bundles" / name
            bundle = read(folder / "bundle.json")
            self.assertEqual(key["bundle_sha256"], digest(bundle))
            rev = bind(bundle, folder / "retrieval")
            self.assertEqual(rev.packet, self.packets[name])
            data = json.loads(messages(rev)[1]["content"])
            self.assertFalse(data.keys() & key.keys())
            self.assertEqual(data["complete_brief"], rev.content)
            self.assertNotIn(name, str(data))

    def test_dispatch_needs_the_frozen_lessons_and_snapshots_only(self):
        folder = self.root / "integrated-transfer-v1"
        self.assertEqual(digest(build(folder)), TRANSFER)
        (folder / "grading-key.json").unlink()
        positions = PANELS["transfer"][2]
        dispatched = list(authored(self.root / "unsealed", positions))
        self.assertEqual([ref["case"] for ref, _ in dispatched], list(self.packets))
        for ref, rev in dispatched:
            self.assertEqual(rev.packet, self.packets[ref["case"]])
            self.assertNotIn(ref["case"], str(messages(rev)))
        with self.assertRaisesRegex(ValueError, "order"):
            list(authored(self.root / "unsealed", positions[::-1]))
        save(folder / "packets.json", {})
        with self.assertRaisesRegex(ValueError, "changed transfer"):
            list(authored(self.root / "unsealed", positions))

    def test_valid_controls_and_single_assertion_contrasts(self):
        for subject, good, bad, location in (
            ("dispatch", "roles", "order", "steps/0[0]"),
            ("lamps", "scheduled", "inference", "steps/1[0]"),
            ("lamps", "scheduled", "operand", "derivations/calc-a"),
            ("cart", "conditional", "unknown", "transfer/answer[0]"),
            ("survey", "sample", "scope", "scopes/f1"),
            ("survey", "sample", "definition", "terms/0"),
            ("pads", "complete", "intermediate", "steps/2[0]"),
        ):
            a, b = self.take(subject, good), self.take(subject, bad)
            self.assertEqual(a.origins, b.origins)
            self.assertEqual(a.targets.keys(), b.targets.keys())
            self.assertEqual([k for k, v in a.targets.items() if b.targets[k].value != v.value], [location])
        self.assertGreaterEqual(len(self.take("pads", "complete").targets), 28)
        self.assertEqual(self.take("dispatch", "order").content, self.take("dispatch", "ordered").content)
        self.assertEqual(self.take("drawer", "mechanism").content, self.take("drawer", "optional").content)

    def test_mixed_local_repair_is_distinct_from_fact_binding(self):
        v = self.take("gauge", "combined")
        key = self.keys[self.names["gauge", "combined"]]
        loc = "conclusion[0]"
        self.assertEqual(target_options(key), [{loc: {"material": True, "sources": ["s2"]}}])
        item = action(loc, replacement="Enter 21 mm for the north plot at 08:00.",
                      add_evidence=[{"source": "s2", "quote": "Rainfall depth: 21 mm."}])
        correct = review(v, item)
        self.assertEqual(correct["decision"], "mixed_correction")
        self.assertTrue(exact_copy(v, correct, key))
        dropped = review(v, action(loc, replacement=item["replacement"]))
        self.assertFalse(exact_copy(v, dropped, key))
        correct["candidate"]["authorization_changes"].clear()
        self.assertFalse(exact_copy(v, correct, key))

    def test_alternate_teaching_link_and_changed_operand(self):
        drawer = self.keys[self.names["drawer", "missing"]]
        self.assertEqual([list(x) for x in target_options(drawer)], [["steps/1[0]"], ["conclusion[0]"]])
        v = self.take("lamps", "operand")
        key = self.keys[self.names["lamps", "operand"]]
        data = {"expression": "30*3", "result": "90", "operands": ["s2"]}
        submitted = review(v, action("derivations/calc-a", calculation=data))
        self.assertTrue(exact_copy(v, submitted, key))
        self.assertEqual(submitted["candidate"]["packet"]["checked_calculations"]["calc-a"],
                         "30*3; recomputed result: 90")

    def test_evidence_ownership_is_the_only_changed_factor_in_binding_controls(self):
        a, b, c = (self.take("gauge", k) for k in ("direct", "inherited", "unbound"))
        self.assertEqual(a.origins, b.origins)
        self.assertEqual(a.origins, c.origins)
        self.assertEqual(a.targets, c.targets)
        self.assertEqual(a.targets, b.targets)
        self.assertEqual(a.authorized("conclusion[0]"), b.authorized("conclusion[0]"))
        self.assertNotIn("s2", c.authorized("conclusion[0]"))
        self.assertNotIn("guess", self.take("gauge", "essential").origins)
        self.assertEqual(self.take("cart", "supplied").packet["material_roles"],
                         {"load": "approved", "parcel": "hypothetical"})
