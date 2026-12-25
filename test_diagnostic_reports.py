"""Rendering tests use small fictional measurements; no access to live results is needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis.diagnostic_accounting import resource_totals, store_text
from analysis.diagnostic_grades import assemble
from analysis.diagnostic_outcomes import describe, responsibilities, summary
from analysis.diagnostic_reports import block_report, comparisons, plain
from briefgen.contracts import digest
from test_diagnostic_grades import example
from test_diagnostic_outcomes import binding_request, scored


def example_ledger():
    usage = {"calls": 3, "execution_verified": 3, "prompt_tokens": 150, "generated_tokens": 123,
             "reasoning_tokens": 25, "call_seconds": 12.5, "median_seconds": 4}
    shared = {"peak_vram_mib": 2000, "peak_process_swap_gib": 0.5, "peak_rss_gib": 8}
    sample = {**shared, "samples": 4, "peak_process_high_water_gib": 9, "min_available_gib": 50,
              "min_gpu_free_mib": 500, "max_temperature_c": 50, "min_free_bytes": 30 * 2**30,
              "host_peak_swap_gib": 0.625, "max_additional_host_swap_gib": 0.125,
              "oom_kills": 0, "swap_in_pages": 1, "swap_out_pages": 2}
    memory = {**shared, "gpu_samples": 10, "host_samples": 15, "peak_pss_gib": 7,
              "min_host_available_gib": 49, "peak_host_swap_gib": 0.75}
    tasks = {"launches": 3, "timed": 3, "released": 3, "truncated": 0, "timed_eval_seconds": 12.4}
    segments = [{"run": "test", "sensors": sample, "server_memory": memory, "startup_seconds": 1,
                 "elapsed_seconds": 15.5, "server_tasks": tasks}]
    return {"segments": segments, "resources": resource_totals(segments), "totals": usage,
            "groups": {"primary": usage}, "remaining_seconds": 120, "study_sha256": "fixture"}


class ReportsTests(TestCase):
    def test_both_phases_and_the_following_checkpoint_remain_distinct(self):
        ledger = example_ledger()
        shared = ledger["segments"][0]
        ledger["segments"] = []
        for position in (38, 73):
            failure = {"attempt": {"position": position, "label": "example.role"}, "wall_seconds": 4,
                       "interruption": {"task": position, "stop_observed": 500, "last_logged_prompt_progress": 12,
                                        "submitted_tokens": 30}}
            if position == 73:
                failure["interruption"]["last_logged_generation_progress"] = 48
            ledger["segments"].append({**shared, "failed_attempt": failure})
        ledger["segments"].extend([{**shared, "checkpoint": {"next": "example.bindings", "next_position": 92}},
                                   shared])
        ledger["resources"] = resource_totals(ledger["segments"])
        ledger["totals"]["timed_calls"] = 1
        ledger.update(before={"model_seconds": 0}, after={"model_seconds": 20.5})
        data = scored(clear=True)
        report = block_report(describe("historical", data), data[3], ledger)
        self.assertEqual(report.count("during prompt processing"), 1)
        self.assertEqual(report.count("during generation"), 1)
        self.assertIn("reported 48 tokens", report)
        self.assertIn("210 tokens submitted", report)
        self.assertIn("150 in returned usage", report)
        self.assertIn("20.500 s", report)
        for file in ("interruption-release.json", "interruption-073-release.json", "checkpoint.json"):
            self.assertEqual(report.count(file), 1)

    def test_an_interruption_is_identified_without_reporting_invented_usage(self):
        ledger = example_ledger()
        event = {"attempt": {"position": 2, "label": "sample.facts"}, "wall_seconds": 4,
                 "interruption": {"task": 7, "stop_observed": 500, "last_logged_prompt_progress": 12,
                                  "submitted_tokens": 30}}
        ledger["segments"][0]["failed_attempt"] = event
        ledger["resources"] = resource_totals(ledger["segments"])
        ledger["totals"]["timed_calls"] = 2
        ledger.update(before={"model_seconds": 100}, after={"model_seconds": 116.5})
        data = scored(clear=True)
        report = block_report(describe("historical", data), data[3], ledger)
        self.assertIn("12 of 30 submitted tokens", report)
        self.assertIn("upper bound of 4.000 seconds", report)
        self.assertIn("2 timed calls", report)
        self.assertIn("180 tokens submitted", report)
        self.assertIn("150 in returned usage", report)
        self.assertIn("16.500 s", report)
        self.assertIn("interruption-release.json", report)

    def test_review_and_copy_failure_reported_separately_under_an_accepted_label(self):
        study, users, key, notes = example(citation=True, prose_only=True)
        record = study["records"]["sample"]
        key["sample"]["expected"] = "accept"
        study["config"]["key_sha256"] = digest(key)
        study["order"] = list(record["calls"])
        for role, call in record["calls"].items():
            call["request_sha256"] = digest(role)
        with patch.dict("scripts.research_q8_scoring.COUNTS", {"sample": (1, 0, 0, 3)}):
            grades, scores = assemble(study, users, key, notes)
        panel = describe("historical", (study, users, key, grades, scores))
        row, = panel["originals"]
        self.assertTrue(row["complete"] and row["science"])
        self.assertFalse(row["strict"])
        self.assertIn("structural_failure", row["flags"])
        self.assertNotIn("execution_failure", row["flags"])
        report = block_report(panel, grades, example_ledger())
        self.assertIn("Isolated copy failed:** no explicit fact attachment for an isolated copy", report)
        self.assertIn("No fresh review", report)

    def test_show_separate_exceptions_and_usage_without_rewriting_evidence(self):
        data = scored(clear=True)
        report = block_report(describe("matched", data), data[3], example_ledger())
        self.assertIn("0/1 strict", report)
        self.assertIn("Facts (incorrect)", report)
        self.assertIn("readings/001.json", report)
        self.assertIn("0.7500 GiB", report)
        self.assertIn("0.1250 GiB", report)
        self.assertIn("15.500 s", report)
        self.assertIn("12.500", report)
        self.assertIn("zero qualification credit", report)
        self.assertNotIn("opaque", report)
        self.assertNotIn("|", plain("text | text"))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "report.md"
            store_text(path, report, True)
            store_text(path, report, False)
            with self.assertRaisesRegex(ValueError, "differs"):
                store_text(path, report + " ", True)

    def test_table_with_distinct_and_paired_results_and_no_application_reviews(self):
        data = scored(citation=True)
        panel = describe("development", data)
        rows = panel["originals"]
        duties = responsibilities(rows, binding_request(data, rows[0]))
        result = panel["summary"]
        contrast = {"by_seed_and_subject": [], "passed": {
            f"{pair}_{axis}": {} for pair in ("implicit_explicit", "fixed_conditional")
            for axis in ("science", "matched", "strict")}}
        report = comparisons({"pairs": [], "repeatability": [], "occurrences": result,
                              "distinct_first": result, "without_shadows": result, "unpaired_valid": summary([]),
                              "responsibilities": duties, "matrix": {"contrasts": contrast, "all": summary([])}})
        self.assertIn("Distinct first | 1 | 3 | 1 | — | — | 1/1", report)
        self.assertIn("Add citation | 2 | 2 | 2", report)
        self.assertIn("Required by key | 1 | 1 | 1 | 0 | 0 | 1", report)
        self.assertIn("Implicit / explicit", report)
        self.assertIn("Structural failure | 0/1 | 0/1 | —", report)
        self.assertIn("Same submitted locations", report)
