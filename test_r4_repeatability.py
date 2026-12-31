from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read
from briefgen.runtime import sha
from scripts import research_q8_r4_repeatability as repeat
from scripts import research_q8_r4_station as station
from scripts.research_q8_r4_continuation import seal


class R4RepeatabilityTests(TestCase):
    def test_detached_supervisor_publishes_runtime_audit_start_before_launch(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            worker = root / "worker"
            worker.mkdir()
            seal(worker / "reservation.json", {"revision": "commit", "panel": 1, "pin": "pin"})

            def launch(cmd, check):
                from types import SimpleNamespace

                self.assertFalse(check)
                self.assertEqual(read(worker / "started.json"), {
                    "epoch": read(worker / "launch.json")["started"], "cmd": cmd, "prior": "-",
                })
                return SimpleNamespace(returncode=0)

            with patch.object(station.subprocess, "run", side_effect=launch):
                self.assertEqual(station.supervise(root, worker, "commit", 1, "pin"), 0)
            self.assertEqual(read(worker / "exit.json")["code"], 0)

    def test_registered_orders_are_exact_reversals_for_each_seed(self):
        for seed in (437, 1437, 2437):
            forward, reverse = [order for s, order in map(repeat.panel_order, range(1, 7)) if s == seed]
            self.assertEqual(forward, reverse[::-1])
            self.assertEqual(sorted(forward), list(range(1, 13)))

    def test_interrupted_reservation_cannot_redispatch(self):
        with TemporaryDirectory() as scratch:
            archive = Path(scratch)
            worker = archive / "q8-1214-r4-repeat-test"
            state = archive / "state"

            def first_only(_state, position, _sha, original, review, **_options):
                review(f"case-{position:02}-review-01", original)

            from types import SimpleNamespace

            original = SimpleNamespace(revision="original")
            with patch.object(repeat, "request_for", return_value={"seed": 437}), \
                    patch.object(repeat.study, "offline_render"), \
                    patch.object(repeat.subprocess, "check_output", return_value=""), \
                    patch.object(repeat.continuation, "trajectory", side_effect=first_only), \
                    patch.object(repeat.continuation, "one_review", side_effect=RuntimeError("interrupted")) as infer:
                args = (archive, state, worker, 1, "pin", {2: original}, None, set(), [], 0.0)
                with self.assertRaisesRegex(RuntimeError, "interrupted"):
                    repeat.panel(*args, live=True)
                with self.assertRaisesRegex(RuntimeError, "uncertain reservation retained"):
                    repeat.panel(*args, live=True)
                infer.assert_called_once()

    def test_gate_tracks_intermediate_harm_and_does_not_require_perfect_initial_detection(self):
        cases, notes = {}, {}
        for number in range(1, 13):
            label = f"case-{number:02}"
            cases[label] = {"status": "accept", "revision": label, "reviews": [{"decision": "decision"}]}
            notes[label] = {
                "revision": label, "sound": True, "basis": "Sound terminal lesson.", "false_acceptance": False,
                "obligations": {key: {"recognized": False, "localized": False, "proposed": False,
                                      "applied": False, "resolved": True}
                                for key in repeat.OBLIGATIONS.get(number, ())},
                "reviews": [{"decision": "decision", "consequential_proposal": False,
                             "consequential_regression": False, "fabricated_evidence": False,
                             "notes": "Unnecessary but harmless correction."}],
            }
        report = {"cases": cases, "panel": 1}
        reading = {"report": digest(report), "assessment": sha(repeat.ASSESSMENT),
                   "reader": "Independent reader", "cases": notes}
        self.assertTrue(repeat.grade(report, reading)["passed"])
        notes["case-01"]["reviews"][0]["consequential_regression"] = True
        self.assertFalse(repeat.grade(report, reading)["passed"])
        notes["case-01"]["revision"] = "stale"
        with self.assertRaisesRegex(ValueError, "stale terminal reading"):
            repeat.grade(report, reading)
