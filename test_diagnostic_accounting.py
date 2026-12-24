"""Test ledger reconciliation against the mock-server campaign and artificial sensors."""
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis import diagnostic_accounting as accounting
from briefgen.contracts import digest, read, save
from briefgen.runtime import sha
from scripts import research_q8_diagnostic_baseline as diag
import test_q8_diagnostic_baseline as fixture


class AccountingTests(TestCase):
    def test_sensors_include_startup_swap_motion_and_device_reserve(self):
        row = {"MemAvailable": 11 * 2**20, "SwapTotal": 4 * 2**20, "SwapFree": 3 * 2**20,
               "oom_kill": 7, "total_mib": 24564, "used_mib": 23400, "temperature_c": 62,
               "free_bytes": 90 * 2**30, "pswpin": 4, "pswpout": 0, "epoch": 100, "hazard": None}
        loaded = {**row, "epoch": 105, "VmHWM": 55 * 2**20, "pid": 99, "SwapFree": 2 * 2**20,
                  "used_mib": 23876, "pswpin": 6, "pswpout": 9}
        with TemporaryDirectory() as root:
            log = Path(root) / "safety.jsonl"
            log.write_text("\n".join(map(json.dumps, (row, loaded))))
            seal = {"samples": 2, "sha256": sha(log)}
            result = accounting.safety_summary(log, seal, 99)
            self.assertEqual(result["max_additional_host_swap_gib"], 1)
            self.assertEqual(result["peak_process_high_water_gib"], 55)
            self.assertEqual(result["min_gpu_free_mib"], 688)
            self.assertEqual((result["swap_in_pages"], result["swap_out_pages"], result["oom_kills"]), (2, 9, 0))
            with self.assertRaisesRegex(ValueError, "unidentified"):
                accounting.safety_summary(log, seal, 98)
            log.write_text("\n".join(map(json.dumps, (row, {**loaded, "temperature_c": 90}))))
            with self.assertRaisesRegex(ValueError, "changed"):
                accounting.safety_summary(log, seal, 99)
            with self.assertRaisesRegex(ValueError, "unsafe"):
                accounting.safety_summary(log, {**seal, "sha256": sha(log)}, 99)

    def test_charge_primary_competition_and_invalid_answer_across_a_restart(self):
        mock = fixture.CampaignTests()
        self.addCleanup(mock.doCleanups)
        mock.setUp()
        for planned in mock.manifest["blocks"].values():
            planned["prompt_tokens"] = sum(r["tokens"] for r in planned["renders"].values())
        mock.interrupt("receipt")
        studies = mock.launch()
        profile = diag.reference(mock.archive)
        sessions, ids = list(profile["sessions"]), set(profile["raw_ids"])
        budget = accounting.Budget(digest(mock.manifest))
        with patch.object(accounting, "safety_summary", return_value={}), patch.object(
                accounting, "REVISION", mock.revision):
            for name, study in studies.items():
                block, rows, _ = accounting.account_block(mock.archive, study, mock.manifest, budget, sessions, ids)
                if name == "matched":
                    self.assertEqual([r["kind"] for r in rows], ["primary"] * 3 + ["writer"])
                    self.assertEqual(len(block["segments"]), 2)
                else:
                    self.assertEqual(rows[0]["contract"], "fail")
                    self.assertEqual(len(rows), 3)
            self.assertEqual((budget.primary, budget.conditional, len(ids)), (6, 1, 8))
            expected = read(mock.archive / mock.names[-1] / "panel/complete.json")
            self.assertEqual(asdict(budget), expected["budget"])
            path = mock.archive / mock.names[0] / "panel/matched/001.receipt.json"
            save(path, {**read(path), "wall_seconds": 0})
            with self.assertRaisesRegex(ValueError, "charge"):
                accounting.account_block(mock.archive, studies["matched"], mock.manifest,
                                         accounting.Budget(digest(mock.manifest)), list(profile["sessions"]),
                                         set(profile["raw_ids"]))
        self.assertEqual(mock.dispatch.call_count, 7)
