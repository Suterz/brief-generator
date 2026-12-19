from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import canonical, save
from briefgen.runtime import sha
from scripts.research_q8_telemetry import server_tasks, startup


LOG = """0.01.000.001 I slot launch_slot_: id  0 | task 0 | processing task, is_child = 0
0.02.000.001 I slot print_timing: id  0 | task 0 | prompt eval time =  200.12 ms /  120 tokens
0.02.000.002 I slot print_timing: id  0 | task 0 |        eval time =  800.45 ms /  100 tokens
0.02.000.003 I slot print_timing: id  0 | task 0 |       total time = 1000.57 ms /  220 tokens
0.02.000.004 I slot      release: id  0 | task 0 | stop processing: n_tokens = 219, truncated = 0
"""


class TelemetryTests(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.calls = {"preflight": {"attempted_generation": False},
                      "answer": {"attempted_generation": True, "started": 10, "prompt_tokens": 120,
                                 "generated_tokens": 100, "prompt_ms": 200.116, "generation_ms": 800.453,
                                 "server_truncated": False, "reasoning_state": "cap-or-near-cap"}}

    def check(self, log):
        path = self.root / "model.log"
        path.write_text(log)
        return server_tasks(path, self.calls, sha(path))

    def test_cap_is_still_a_full_server_task_and_preflight_has_none(self):
        result = self.check(LOG)
        self.assertEqual(result["launches"], 1)
        self.assertEqual(result["timed_eval_seconds"], 1.001)
        self.assertFalse(result["issues"])
        self.assertEqual(self.calls["answer"]["reasoning_state"], "cap-or-near-cap")
        with self.assertRaisesRegex(ValueError, "log changed"):
            server_tasks(self.root / "model.log", self.calls, "different")

    def test_extra_generation_is_counted_even_if_it_reuses_a_task_number(self):
        for extra in (LOG, LOG.replace("task 0", "task 103")):
            result = self.check(LOG + extra)
            self.assertEqual((result["launches"], result["timed"], result["released"]), (2, 2, 2))
            self.assertIn("2 server launches for 1 client calls", result["issues"])
        self.assertTrue(self.check("")["issues"])

    def test_missing_release_timing_usage_and_context_truncation_are_visible(self):
        for log in (LOG.split("0.02.000.004")[0], LOG.replace("200.12", "200.11"),
                    LOG.replace("120 tokens", "121 tokens"), LOG.replace("219", "220")):
            self.assertTrue(self.check(log)["issues"])
        result = self.check(LOG.replace("truncated = 0", "truncated = 1"))
        self.assertEqual(result["truncated"], 1)
        self.assertIn("task 0: truncated", result["issues"])

    def test_startup_samples_must_match_the_worker_server_and_measured_files(self):
        run = "q8-1214-example"
        worker = self.root / run
        (worker / "panel").mkdir(parents=True)
        out = self.root / "reports-1214/baselines" / ("startup-" + run)
        out.mkdir(parents=True)
        self.assertIsNone(startup(self.root, run + "-absent"))
        source = out.parent / "startup_memory.py"
        source.write_text("test fixture")
        receipts = {"started.json": {"epoch": 1}, "launch.json": {"pid": 10, "identity": ["boot", "50"]},
                    "panel/environment.json": {"started_epoch": 2, "boot": "boot"},
                    "panel/runtime.json": {"pid": 11}, "panel/loaded.json": {},
                    "panel/load.json": {"startup_seconds_including_weight_verification": 4},
                    "panel/native-probes.json": [], "panel/study.json": {}}
        for key, value in receipts.items():
            save(worker / key, value)
        (out / "gpu-memory.csv").write_text("2026/12/19 12:00:00.000, 0, 1480, 24564\n")
        host = out / "host-memory.jsonl"
        host.write_bytes(b"".join(canonical({"epoch": n, "oom_kill": 1, "stall_some_us": n, "stall_full_us": 0,
                                            "pid": 11, "VmRSS": n * 2**20}) + b"\n" for n in (3, 5)))
        state = {"run": run, "worker_pid": 10, "worker_start": 1, "started": 1.1, "ended": 7, "session_start": 2,
                 "boot": "boot", "ready": True, "page_bytes": 4096, "server_pid": 11, "startup_seconds": 4,
                 "owner": {"pid": 11, "log": str(worker / "panel/model.log"), "process_identity": ["boot", "51"]},
                 "api_usd": 0, "new_inference": 0, "source": sha(source),
                 "measurements": {p.name: sha(p) for p in out.iterdir()},
                 "receipts": {k: sha(worker / k) for k in receipts}}
        save(out / "observer.json", state)
        m = startup(self.root, run)["memory"]
        self.assertEqual((m["peak_rss_gib"], m["peak_vram_mib"], m["stall_some_us"], m["oom_kill"]), (5, 1480, 2, 0))
        save(out / "observer.json", dict(state, server_pid=12))
        with self.assertRaisesRegex(ValueError, "another server"):
            startup(self.root, run)
        save(out / "observer.json", state)
        host.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "changed startup"):
            startup(self.root, run)
