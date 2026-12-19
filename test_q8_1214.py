from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scripts import fetch_deepseek_1214 as fetch


class PackageTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.data = b"GGUF123456"
        self.item = {"path": "Q8_0/test.gguf", "size": len(self.data),
                     "lfs": {"oid": sha256(self.data).hexdigest()}}
        self.file = self.folder / "test.gguf"
        self.partial = self.file.with_suffix(".gguf.part")

    def test_nine_shards_include_the_native_lookup(self):
        self.assertEqual(sum(row["size"] for row in fetch.FILES), 514_520_947_494)
        self.assertEqual(len(fetch.FILES), 9)
        self.assertEqual(fetch.FILES[7]["size"], 208_902_215_392)
        self.assertEqual(fetch.FILES[7]["lfs"]["oid"],
                         "0028dae06aef88321440d5177aee668f07075ab3b271984696aada010c3e0f02")
        self.assertIn("Q8_0-00008-of-00009.gguf", fetch.FILES[7]["path"])

    def test_resume_accounts_for_partial_bytes_and_publishes_one_copy(self):
        self.partial.write_bytes(self.data[:4])
        inode = self.partial.stat().st_ino
        with patch.object(fetch.shutil, "disk_usage", return_value=SimpleNamespace(free=fetch.RESERVE + 6)):
            fetch.check_space(self.folder, [self.item])
            with patch.object(fetch, "CHUNK", 4), patch.object(fetch, "byte_range",
                      side_effect=[BytesIO(self.data[4:8]), BytesIO(self.data[8:])]) as req:
                receipt = fetch.download(self.folder, self.item)
                self.assertEqual([r.args[1:] for r in req.call_args_list], [(4, 7), (8, 9)])
                self.assertEqual(receipt, fetch.download(self.folder, self.item))
        self.assertFalse(self.partial.exists())
        self.assertEqual(self.file.read_bytes(), self.data)
        self.assertEqual(self.file.stat().st_ino, inode)
        self.assertEqual(receipt, fetch.snapshot(self.file))

    def test_fail_closed_on_space_hash_and_link_ambiguity(self):
        with patch.object(fetch.shutil, "disk_usage", return_value=SimpleNamespace(free=fetch.RESERVE + 9)):
            with self.assertRaisesRegex(ValueError, "80 GB"):
                fetch.check_space(self.folder, [self.item])
        self.partial.write_bytes(b"bad!" + self.data[4:])
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            fetch.download(self.folder, self.item)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.partial.read_bytes()[:4], b"bad!")
        self.file.symlink_to(self.partial)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            fetch.check_space(self.folder, [self.item])

    def test_reject_full_or_misaligned_range_before_writing(self):
        for code, header in [(200, None), (206, "bytes 1-4/10"), (206, "bytes 0-3/12")]:
            response = BytesIO(b"ignored")
            response.status = code
            response.headers = {"Content-Range": header}
            with patch.object(fetch, "urlopen", return_value=response), self.assertRaisesRegex(ValueError, "range"):
                fetch.byte_range(self.item, 0, 3)
            self.assertTrue(response.closed)
