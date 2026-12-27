from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read, save
from scripts import research_q8_alternate_packet as alternate


class AlternateStartupRecovery(TestCase):
    def setUp(self):
        self.archive = Path(self.enterContext(TemporaryDirectory()))
        self.plan = {"reasoning_limit": 2048}
        self.previous = self.archive / "predecessor"
        panel = self.previous / "panel"
        panel.mkdir(parents=True)
        alternate.reserve(self.archive, panel, self.plan, None)
        save(panel / "experiment.json", self.plan)
        (panel / "safety.jsonl").touch()
        save(self.previous / "launch.json", {"pid": 123, "identity": ["old", "1"]})
        save(self.previous / "ended.json", {"code": 1})
        (self.previous / "exit-code").write_text("1\n")
        (self.previous / "run.log").write_text(
            "ValueError: Qwen3.8 Q8 does not match its pinned download receipt\n")
        self.enterContext(patch.object(alternate, "process_identity", return_value=None))

    def test_recovers_once_without_replacing_the_original_reservation(self):
        alternate.reserve(self.archive, self.archive / "recovery/panel", self.plan, self.previous.name)
        mark = self.archive / f"alternate-packet-{digest(self.plan)}.startup-recovery.json"
        reservation = mark.with_name(f"alternate-packet-{digest(self.plan)}.reserved")
        self.assertEqual(reservation.read_text(), "predecessor\n")
        self.assertEqual(read(mark)["prior_model_calls"], 0)
        with self.assertRaisesRegex(ValueError, "cannot overwrite an attempt"):
            alternate.reserve(self.archive, self.archive / "another/panel", self.plan, self.previous.name)

    def test_any_runtime_or_call_file_prevents_recovery(self):
        for name in ("runtime.json", "review-001.input.json"):
            path = self.previous / "panel" / name
            path.touch()
            with self.assertRaisesRegex(ValueError, "zero calls"):
                alternate.reserve(self.archive, self.archive / "recovery/panel", self.plan, self.previous.name)
            path.unlink()
