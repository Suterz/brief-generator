from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from analysis.integrated_memory import characterize, monitor
from scripts.research_holistic import memory_snapshot


class MemoryTests(TestCase):
    def test_startup_peak_and_separate_shutdown_sample(self):
        trace = [{"epoch": 1, "hazard": None}, {"epoch": 21, "pid": 1, "VmSwap": 160, "hazard": None},
                 {"epoch": 40, "pid": 1, "VmSwap": 140, "hazard": None},
                 {"epoch": 16000, "pid": 1, "VmSwap": 1300000, "hazard": "excess swap"}]
        self.assertEqual(monitor(trace, 1, True)["four_hour_peak_kib"], 160)
        self.assertEqual(monitor(trace, 1, True)["process_swap_peak_kib"], 1300000)
        self.assertEqual(monitor(trace[:-1], 1, False)["process_samples"], 2)
        with self.assertRaisesRegex(ValueError, "safety stop"):
            monitor(trace, 1, False)
        with self.assertRaisesRegex(ValueError, "wrong process"):
            monitor(trace, 2, True)

    def test_file_and_private_pages_are_distinct(self):
        with TemporaryDirectory() as tmp:
            proc = Path(tmp)
            (proc / "meminfo").write_text("MemAvailable: 5000 kB\nCached: 800 kB\nActive(anon): 200 kB\n")
            (proc / "vmstat").write_text("pswpout 40\npgscan_kswapd 201\nworkingset_refault_file 72\n")
            pid = proc / "42"
            pid.mkdir()
            (pid / "status").write_text("VmRSS: 730 kB\nRssFile: 600 kB\nRssAnon: 130 kB\nVmSwap: 80 kB\n")
            (pid / "smaps_rollup").write_text("Pss: 720 kB\nPss_Anon: 130 kB\nPss_File: 590 kB\n")
            (pid / "stat").write_text("42 (server pool) S 1 2 3 4 5 6 7 8 99 10")
            sample = memory_snapshot(42, proc)
            self.assertEqual(sample["Pss_Anon"] + sample["Pss_File"], sample["Pss"])
            self.assertEqual(sample["RssAnon"] + sample["RssFile"], sample["VmRSS"])
            self.assertEqual(sample["process_major_faults"], 99)
            self.assertEqual(sample["pgscan_kswapd"], 201)
            self.assertEqual(sample["workingset_refault_file"], 72)
            self.assertEqual(memory_snapshot(43, proc), memory_snapshot(None, proc))
            self.assertNotIn("VmSwap", memory_snapshot(43, proc))

    def test_old_process_trace_and_matching_kernel_interval(self):
        seconds = (0, 8000, 15000, 22000, 23000)
        data = [{"epoch": t, "VmSwap": swap, "MemAvailable": 5000, "process_major_faults": 200 + t,
                 "pswpout": 11 + t} for t, swap in zip(seconds, (0, 500, 600, 300000, 1200000))]
        def system(hour, amount):
            return {"timestamp": {"date": "1970-01-01", "time": hour},
                    "memory": dict(anonpg=amount, avail=5000, cached=8000-amount, commit=500),
                    "swap-pages": {}, "paging": {}}
        series = [system("06:00:00", 300), system("06:10:00", 200)]
        report = characterize(data, series)
        self.assertEqual(report["four_hour_peak_kib"], 500)
        self.assertEqual(report["six_hour_peak_kib"], 600)
        self.assertEqual(report["crossing_seconds"], 22000)
        self.assertEqual(report["system_interval"]["change_kib"]["anonpg"], -100)
        self.assertEqual(report["system_interval"]["change_kib"]["cached"], 100)
        self.assertNotIn("crossing_seconds", characterize(data[:3], series))
        with self.assertRaisesRegex(ValueError, "process boundary"):
            characterize(data[:-1], series)
        with self.assertRaisesRegex(ValueError, "unordered"):
            characterize(data[::-1], series)
