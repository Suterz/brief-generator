from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import save
from scripts.research_q8_metrics import measure


class AccountingTests(TestCase):
    def test_timed_cap_counts_toward_cost_and_not_completions(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            stamp = datetime(2026, 12, 19, 11, tzinfo=timezone.utc).timestamp()
            save(out / "host-memory.jsonl", {"epoch": stamp + 1, "VmRSS": 2**20, "VmSwap": 2**18})
            (out / "gpu-memory.csv").write_text(
                "timestamp, index, memory.used [MiB], memory.total [MiB]\n"
                "2026/12/19 12:00:01.001, 0, 15000, 24564\n2026/12/19 12:01:12.110, 0, 22000, 24564\n")
            save(out / "environment.json", {"api_usd": 0, "started_epoch": stamp - 10})
            save(out / "finished.json", {"end_epoch": stamp + 100})
            save(out / "A.case.input.json", {"request": {"messages": [], "seed": 437}})
            save(out / "A.case.preflight.json", {"rendered_tokens": 5000, "reserved_headroom": 5776})
            usage = {"prompt_tokens": 5000, "completion_tokens": 12123}
            save(out / "A.case.response.json", {"usage": usage, "choices": [{"message": {"content": "Final."}}]})
            save(out / "A.case.json", {"fingerprint": "example", "status": "complete", "finish_reason": "stop",
                                      "started_epoch": stamp, "wall_seconds": 20, "reasoning_tokens": 12000})
            save(out / "A.case.verification.json", {"status": "complete", "scorable": False, "usage": usage,
                                                   "reasoning_state": "cap-or-near-cap", "fingerprint": "example"})
            save(out / "B.case.verification.json", {"status": "preflight_failure", "scorable": False})
            save(out / "C.case.request-wire.json", {"chat_template_kwargs": {"enable_thinking": False}})
            result = measure(out)
            self.assertEqual(result["summary"]["attempts"], 3)
            self.assertEqual(result["summary"]["calls"], 1)
            self.assertEqual(result["summary"]["execution_verified"], 0)
            self.assertEqual(result["summary"]["call_seconds"], 20)
            self.assertEqual(result["elapsed_seconds_including_waits"], 110)
            self.assertEqual(result["stages"]["A"]["reasoning_tokens"], 12000)
            self.assertEqual(result["stages"]["A"]["peak_vram_mib"], 15000)
            self.assertEqual(result["stages"]["A"]["peak_process_swap_gib"], .25)
            self.assertEqual(result["stages"]["B"]["calls"], 0)
            self.assertIsNone(result["stages"]["B"]["peak_rss_gib"])
            self.assertEqual(result["stages"]["extraction"]["status"], {"interrupted": 1})
            self.assertEqual(result["server_memory"]["peak_vram_mib"], 22000)
            self.assertEqual(result["api_usd"], 0)
