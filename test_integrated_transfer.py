import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis.integrated_transfer import build
from briefgen.contracts import digest, read
from briefgen.review_bundle import bind
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import messages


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
