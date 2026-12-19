from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.runtime import sha
from scripts.research_q8_recovery import identities, publication, snapshot, verify_files


class RecoveryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.q8, self.iq2 = self.root / "q8", self.root / "iq2"
        self.q8.mkdir()
        self.iq2.mkdir()
        self.data = b"GGUF" + bytes(range(124))
        self.weight = self.q8 / "copy.gguf"
        self.weight.write_bytes(self.data)
        self.lookup = self.iq2 / "source.gguf"
        self.lookup.write_bytes(self.data)
        self.alias = self.iq2 / "split.gguf"
        self.alias.symlink_to(self.lookup.name)
        self.dedicated = {self.weight.name: snapshot(self.weight)}
        self.retained = {self.lookup.name: len(self.data)}

    def check(self):
        return identities(self.q8, self.iq2, self.dedicated, self.retained, self.alias.name, self.lookup.name)

    def test_separate_copies_required_even_for_equal_contents(self):
        self.assertEqual(self.check()["dedicated"], self.dedicated)
        self.weight.unlink()
        self.weight.hardlink_to(self.lookup)
        with self.assertRaisesRegex(ValueError, "dedicated regular file"):
            self.check()
        self.weight.unlink()
        self.weight.symlink_to(self.lookup)
        with self.assertRaisesRegex(ValueError, "dedicated regular file"):
            self.check()

    def test_original_alias_file_state_and_contents_are_fixed(self):
        self.weight.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "identity"):
            self.check()
        self.alias.unlink()
        self.alias.symlink_to(self.weight)
        with self.assertRaisesRegex(ValueError, "alias"):
            self.check()

    def test_a_fallback_cannot_override_changed_or_escaping_evidence(self):
        index = {"copy.gguf": sha(self.weight)}
        verify_files(self.iq2, index, fallback=self.q8)
        (self.iq2 / "copy.gguf").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "recovery file"):
            verify_files(self.iq2, index, fallback=self.q8)
        with self.assertRaisesRegex(ValueError, "recovery file"):
            verify_files(self.iq2, {"../q8/copy.gguf": sha(self.weight)})

    def test_publisher_must_supply_the_same_header_and_size(self):
        item = {"path": "folder/" + self.weight.name, "size": 1000}
        manifest = {"files": [item]}
        for status, size, data in ((206, 1000, self.data), (200, 1000, self.data), (206, 999, self.data),
                                   (206, 1000, b"GGUF" + bytes(124))):
            response = BytesIO(data)
            response.status = status
            response.headers = {"Content-Range": f"bytes 0-127/{size}"}
            with patch("scripts.research_q8_recovery.backbone.manifest", return_value=manifest), \
                    patch("scripts.research_q8_recovery.urlopen", return_value=response):
                if (status, size, data) == (206, 1000, self.data):
                    self.assertEqual(publication(self.q8, manifest)["header_sha256"][self.weight.name], sha(self.weight))
                else:
                    with self.assertRaises(ValueError):
                        publication(self.q8, manifest)
