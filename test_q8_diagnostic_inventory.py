from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, save
from scripts import research_q8_diagnostic_cases as cases
from scripts import research_q8_diagnostic_inventory as inv
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_scoring import required


class InventoryTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory())) / "diagnostic"
        cases.build(self.folder)
        self.matrix = cases.inspect(self.folder)

    def test_independent_contrasts_preserve_full_application_context(self):
        users, key = self.matrix
        self.assertEqual(Counter(ref["expected"] for ref in key.values()), {"accept": 8, "material_correction": 8})
        self.assertEqual([digest(users), digest(key)], list(inv.MATRIX[:2]))
        self.assertEqual(len(inv.index_files(self.folder)), 50)
        for i in range(0, 16, 4):
            group = list(key.values())[i:i + 4]
            self.assertEqual({r["subject"] for r in group}, set(cases.CARDS))
            self.assertEqual({r["variant"] for r in group}, set(cases.VARIANTS))
        for case, user in users.items():
            packet = check_packet(user)
            ref = key[case]
            self.assertIn(ref["target"], packet["citation_map"])
            self.assertEqual(list(required(ref)), [ref["target"]] if ref["example_repair"] else [])
            self.assertNotIn(ref["decisive_basis"], user["content"])
            self.assertNotIn(case, user["content"])
            self.assertEqual(len(packet["retained_excerpts"]), 1)
            self.assertEqual(list(packet["checked_calculations"]), [])

    def test_tampered_key_snapshot_and_missing_case_are_detected(self):
        users, key = self.matrix
        altered = deepcopy(key)
        altered["item-01"]["example_repair"] = "Different correction."
        save(self.folder / "key.json", altered)
        with self.assertRaises(ValueError):
            cases.inspect(self.folder)
        with self.assertRaisesRegex(ValueError, "cross-topic"):
            inv.batch(None, "premises-437", (users, altered))
        save(self.folder / "key.json", key)
        retrieval = self.folder / "bundles/item-01/retrieval"
        saved, = retrieval.glob("*.raw")
        saved.write_bytes(b"another source")
        with self.assertRaises(ValueError):
            cases.inspect(self.folder)
        users.pop("item-02")
        save(self.folder / "messages.json", users)
        with self.assertRaisesRegex(ValueError, "missing"):
            cases.inspect(self.folder)

    def test_seed_is_only_wire_difference_and_both_orders_are_pinned(self):
        blocks, settings = [], []
        # The actual token vectors are subsequently checked with the pinned tokenizer on both hosts.
        with patch.object(inv, "offline_render", side_effect=[
                {"tokens": 2000 + (2193 if i % 16 == 0 else 0)} for i in range(32)]):
            for seed in (437, 1437):
                block = f"premises-{seed}"
                values = inv.batch(None, block, self.matrix)
                self.assertTrue(all(roles == ["applications"] for roles in values[0]["roles"].values()))
                self.assertEqual(values[0]["qualification_credit"], 0)
                requests, _ = inv.render_batch(block, values, None, {})
                blocks.append(list(requests))
                self.assertTrue(all(req.pop("seed") == seed for req in requests.values()))
                settings.append(requests)
        self.assertEqual(blocks[0], blocks[1])
        self.assertEqual(settings[0], settings[1])
        self.assertEqual(sum(v[1] for v in inv.BLOCKS.values()), 321)
        self.assertEqual(sum(v[2] for v in inv.BLOCKS.values()), 1071861)
        self.assertEqual(list(inv.BLOCKS), ["matched", "development", "premises-437", "premises-1437", "historical"])

    def test_no_grade_or_alternate_user_enters_the_request(self):
        values = inv.batch(None, "premises-437", self.matrix)
        job = next(iter(values[-1].values()))
        job["input"].append({"role": "user", "content": "Other evidence."})
        with self.assertRaisesRegex(ValueError, "multiple packets"):
            inv.render_batch("premises-437", values, None, {})
        with self.assertRaises(KeyError):
            inv.batch(None, "core", self.matrix)
