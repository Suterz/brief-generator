"""Test ledger reconciliation against the mock-server campaign and artificial sensors."""
from dataclasses import asdict
import csv
from io import StringIO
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
    def test_second_failure_cannot_substitute_for_first_or_claim_a_receipt(self):
        budget = accounting.Budget("head")
        module = accounting.tail
        run = accounting.stopped.RESUME
        expected = {"run": run, "position": module.POSITION, "label": module.STOP,
                    "kind": "primary", "block": module.BLOCK}
        audit = {"execution": False, "raw_id": None, "response_sha256": None}
        with TemporaryDirectory() as directory:
            folder = Path(directory) / run / "panel" / module.BLOCK
            folder.mkdir(parents=True)
            save(folder / (module.STOP + ".input.json"), {"request": {"seed": 437}})
            meter = accounting.transaction(folder, module.STOP, [], [])
            event = {"audit": audit, "attempt": {**expected, "before": asdict(budget)},
                     "wall_seconds": 3, "prompt_tokens": 0, "generated_tokens": 0, "reasoning_tokens": 0,
                     "files": meter["artifacts"], "interruption": {
                         "earliest_start": 100, "confirmed_absent_by": 103, "stop_observed": 102,
                         "last_logged_prompt_progress": 120, "submitted_tokens": 120,
                         "last_logged_generation_progress": 46, "returned_usage": None, "reason": "excess swap",
                         "memory_within_bound": accounting.memory([], [])}}
            with patch.dict(accounting.INCIDENTS, {run: (module, 38, digest(event))}), patch.object(
                    accounting, "samples", return_value=([], [])):
                for change in [{"run": accounting.stopped.ORIGINAL}, {"position": 38},
                               {"label": accounting.stopped.STOP}]:
                    with self.assertRaisesRegex(ValueError, "interruption"):
                        accounting.reconcile_stop(folder, event, {**expected, **change}, meter, audit, budget)
                with self.assertRaisesRegex(ValueError, "changed charge"):
                    accounting.reconcile_stop(folder, {**event, "wall_seconds": 2}, expected, meter, audit, budget)
                result = accounting.reconcile_stop(folder, event, expected, meter, audit, budget)
                self.assertIsNone(result["receipt"])
                self.assertEqual(result["last_logged_generation_progress"], 46)
                self.assertEqual((budget.primary, budget.model_seconds, budget.generated_tokens), (1, 3, 0))
                save(folder / "073.receipt.json", {})
                with self.assertRaisesRegex(ValueError, "invented answer"):
                    accounting.reconcile_stop(folder, event, expected, meter, audit, accounting.Budget("head"))

    def test_enumerate_missing_telemetry_separately_from_the_conservative_charge(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            save(folder / "sample.input.json", {"request": {"seed": 437, "temperature": 1.0}})
            meter = accounting.transaction(folder, "sample", [], [])
        audit = {key: None for key in ("contract", "raw_id", "rendered_sha256", "token_ids_sha256",
                                     "response_sha256", "final_sha256", "reasoning_sha256")}
        audit.update(execution=False, request_sha256=meter["request_sha256"], status="interrupted")
        event = {"audit": audit, "api_usd": 0, "interruption": {"memory_within_bound": {"peak_rss_gib": 12}},
                 "attempt": {"run": "test", "label": "sample", "block": "fixture", "position": 2}}
        row = accounting.call_row(event, meter, "example", "role", "primary",
                                  {"receipt": None, "failure_upper_seconds": 3, "failure_charge": "entry"})
        normal = {"status": "complete", "receipt": "settlement", "wall_seconds": 1, "raw_id": "new"}
        first, failed = csv.DictReader(StringIO(accounting.csv_text([normal, row])))
        self.assertEqual(first["failure_upper_seconds"], "")
        self.assertEqual((failed["status"], failed["peak_rss_gib"], failed["failure_upper_seconds"]),
                         ("interrupted", "12", "3"))
        for field in ("receipt", "raw_id", "wall_seconds", "prompt_tokens", "generated_tokens",
                      "reasoning_state", "retokenized_final", "start_utc", "end_utc"):
            self.assertEqual(failed[field], "")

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
