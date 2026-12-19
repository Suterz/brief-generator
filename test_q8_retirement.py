from contextlib import redirect_stdout
import fcntl
from io import StringIO
import mmap
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import read, save
from briefgen.runtime import sha
from scripts import research_q8_retirement as retire


class RetirementTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.models = self.root / "models"
        self.files = {}
        for directory, count in (("deepseek", 6), (retire.DIRECTORY, 9), (retire.DEDICATED, 9)):
            folder = self.models / directory
            folder.mkdir(mode=0o700, parents=True)
            for n in range(count):
                name = f"{directory}/{n}.gguf"
                (self.models / name).write_bytes(b"example")
                self.files[name] = {"stamp": retire.snapshot(self.models / name), "sha256": sha(self.models / name)}
        self.targets = [f"{n}.gguf" for n in range(9)]
        self.dedicated = self.models / retire.DEDICATED
        self.sample = self.dedicated / "8.gguf"
        self.receipt = self.dedicated / "assembly.json"
        self.receipt.write_text("retained")
        self.alias = self.models / "deepseek/split.gguf"
        self.alias.symlink_to("5.gguf")
        self.out = self.root / "audit"
        self.out.mkdir()

    def release(self, *, remove=True):
        with patch.object(retire, "DEDICATED_BYTES", 9 * len(b"example")), redirect_stdout(StringIO()):
            return retire.release(self.models, self.files, self.targets, self.out, {}, retire=remove)

    def test_default_run_retains_every_model_and_commits_original_hashes(self):
        result = self.release(remove=False)
        self.assertEqual(result["removed_bytes"], 0)
        self.assertEqual(read(self.out / "verified.json")["files"], self.files)
        self.assertTrue(all((self.models / k).is_file() for k in self.files))

    def test_dedicated_disposable_set_only_and_no_overwrite_of_receipts(self):
        self.release(remove=False)
        with self.assertRaises(FileExistsError):
            self.release()
        self.assertTrue(all((self.models / k).is_file() for k in self.files))
        self.out = self.root / "release"
        self.out.mkdir()
        result = self.release()
        self.assertEqual(result["removed"], [f"{retire.DEDICATED}/{n}" for n in self.targets])
        self.assertEqual(list(self.dedicated.iterdir()), [self.receipt])
        self.assertEqual(self.alias.readlink(), Path("5.gguf"))
        self.assertEqual(self.receipt.read_text(), "retained")
        self.assertEqual(len(self.files.keys() - set(result["removed"])), 15)
        for name in self.files.keys() - set(result["removed"]):
            self.assertEqual(retire.snapshot(self.models / name), self.files[name]["stamp"])

    def test_existing_reader_or_mapping_prevents_removal_of_every_file(self):
        with self.sample.open("rb") as reader:
            with self.assertRaises(BlockingIOError):
                self.release()
            mapping = mmap.mmap(reader.fileno(), 0, access=mmap.ACCESS_READ)
        with mapping, self.assertRaises(BlockingIOError):
            self.release()
        self.assertFalse((self.out / "verified.json").exists())
        self.assertTrue(all((self.models / k).is_file() for k in self.files))

    def test_new_reader_triggers_lease_break_and_inhibits_release(self):
        with retire.exclusive_files(self.models, self.files) as check:
            with self.assertRaises(BlockingIOError):
                os.open(self.sample, os.O_RDONLY | os.O_NONBLOCK)
            with self.assertRaisesRegex(ValueError, "lease lost"):
                check(next(iter(self.files)))

    def test_changed_retained_content_shared_alias_and_altered_scope_block_the_batch(self):
        stamps = {name: row["stamp"] for name, row in self.files.items()}
        hashes = {name: row["sha256"] for name, row in self.files.items()}
        hashes["deepseek/0.gguf"] = "mismatch"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            retire.verify_content(self.models, stamps, hashes)
        with self.assertRaisesRegex(ValueError, "shared"):
            retire.verify_content(self.models, {**stamps, "extra": stamps["deepseek/0.gguf"]},
                                  {**hashes, "extra": "mismatch"})
        self.targets[0] = "../deepseek/0.gguf"
        with self.assertRaisesRegex(ValueError, "scope"):
            self.release()
        self.targets[0] = "0.gguf"
        self.alias.write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.release()
        self.assertEqual(len(list(self.dedicated.glob("*.gguf"))), 9)

    def test_both_existing_workspace_locks_are_required_and_released_on_conflict(self):
        paths = [self.root / k for k in ("research.lock", "gpu.lock")]
        with self.assertRaisesRegex(ValueError, "missing"):
            with retire.workspace_locks(paths):
                self.fail()
        for path in paths:
            path.touch()
        for path in paths:
            with path.open("rb") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                with self.assertRaises(BlockingIOError), retire.workspace_locks(paths):
                    self.fail()
        with retire.workspace_locks(paths):
            for path in paths:
                with path.open("rb") as probe, self.assertRaises(BlockingIOError):
                    fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_pass_flags_alone_or_duplicate_runs_never_authorize_retirement(self):
        with patch.object(retire, "previous_stages", return_value=([], {})) as replay:
            for runs in (["first"], ["first", "first"], ["first", "repeat"]):
                with self.assertRaisesRegex(ValueError, "four-case passes"):
                    retire.evidence(self.root, self.out, {"clean": True}, None, runs)
            replay.assert_called_once()

    def test_output_outside_the_authorized_workstation_is_rejected_before_writing(self):
        with self.assertRaisesRegex(ValueError, "dedicated research workstation"):
            retire.run(self.root, self.out / "panel", self.receipt, {}, ["a", "b"], retire=True)
        self.assertFalse((self.out / "panel").exists())

    def test_workstation_requires_matching_evidence_and_rechecks_the_survivors(self):
        home = self.root
        root = home / "ai/autonomous-daily/researched-video/quality-30"
        archive = root / "reviewer-v8"
        out = archive / "q8-retire-1017-test/panel"
        copy = archive / "local-copy.json"
        out.parent.mkdir(parents=True)
        self.models.rename(root / "models")
        for path in (archive / "qualification-worker.lock", home / "ai/storyboard-build/v2/gpu.lock"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        (archive / retire.RECOVERY / "static").mkdir(parents=True)
        save(archive / retire.RECOVERY / "static/inventory.json",
             {"retained_iq2": {"alias": "split.gguf", "shared_target": "5.gguf"}})
        pin = {"proof": "separate local readings"}
        identity = {"dedicated": self.targets, "publication": {"example": True}}
        with patch.object(Path, "home", return_value=home), patch.object(retire, "station_tokenizer"), \
                patch.object(retire, "evidence", return_value=pin), patch.object(retire, "check_inventory"), \
                patch.object(retire, "model_files", return_value=(identity, self.files)) as inventory, \
                patch.object(retire, "installed") as installed, redirect_stdout(StringIO()), \
                patch.object(retire, "DEDICATED_BYTES", len(b"example") * 9):
            save(copy, {"proof": "changed"})
            with self.assertRaisesRegex(ValueError, "evidence differ"):
                retire.run(root, out, copy, {}, ["a", "b"], retire=True)
            inventory.assert_not_called()
            save(copy, pin)
            out = archive / "q8-retire-1017-matched/panel"
            out.parent.mkdir()
            retire.run(root, out, copy, {}, ["a", "b"], retire=True)
            installed.assert_called_once_with(root / "models" / retire.DIRECTORY)
        report = read(out / "finished.json")
        self.assertEqual((len(report["removed"]), len(report["retained"]), report["removed_bytes"]), (9, 15, 63))
        self.assertEqual(report["verified_sha256"], sha(out / "verified.json"))
        self.assertEqual(read(out / "evidence.json"), pin)
