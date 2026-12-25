"""Only a clean, verified boundary may start another serving interval."""
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from analysis import diagnostic_tail as tail
from briefgen.contracts import digest, read, save
from scripts import research_q8_diagnostic_baseline as base, research_q8_direct as direct
from scripts.research_q8_capture import body
import test_q8_diagnostic_baseline as fixtures
from test_q8_resolution import fixture


def healthy():
    return {"epoch": time.time(), "MemAvailable": 60 * 2**20, "SwapFree": 3 * 2**20, "oom_kill": 0,
            "total_mib": 24564, "used_mib": 1, "temperature_c": 40, "free_bytes": 90 * 2**30}


class TailTests(TestCase):
    def test_wrong_order_and_unrecognized_stops_are_refused(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "incident archive"):
                tail.incident(Path(directory))
        for names in [[], tail.PREFIX[::-1], [*tail.PREFIX, tail.name_for(3)], [*tail.PREFIX, tail.first.RESUME]]:
            with self.assertRaisesRegex(ValueError, "ordered history"):
                tail.run(None, None, None, None, names)
        with patch.object(tail, "restore", return_value=({}, None)):
            with self.assertRaisesRegex(ValueError, "incomplete campaign"):
                tail.run(None, None, None, None, tail.PREFIX, audit=True)

    def test_resource_and_time_checks(self):
        sample = healthy()
        tail.healthy(sample)
        for changed in [{"MemAvailable": 2**20}, {"oom_kill": 1}, {"used_mib": 23760}, {"pid": 34}]:
            with self.assertRaisesRegex(ValueError, "recovered"):
                tail.healthy({**sample, **changed})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "safety.jsonl"
            row = {**sample, "pid": 21, "hazard": None}
            save(path, row)
            tail.verify_safety(path, 21)
            for changed in [{"VmSwap": 2**20 + 1}, {"pid": 22}, {"hazard": "excess swap"}]:
                save(path, {**row, **changed})
                with self.assertRaisesRegex(ValueError, "safety log"):
                    tail.verify_safety(path, 21)
        self.assertFalse(tail.due(17, 14399.9))
        self.assertTrue(tail.due(18, 8000))
        self.assertTrue(tail.due(11, 14400))

    def test_foreign_or_missing_cancel_task(self):
        telemetry = {"issues": [tail.ISSUE], "timed": 34, "released": 34, "launches": 35, "truncated": 0}
        log = ("task 100462 | processing task, is_child = 0\n"
               "task 100462 | prompt processing, n_tokens =   8116, progress = 1.00\n"
               "task 100462 | n_gen = 4863\ncancel task, id_task = 100462\n")
        logs = {"requests": {tail.STOP: {}}, "session_sha256": {"model.log": "test"}}
        with TemporaryDirectory() as directory, patch.object(base, "server_tasks", return_value=telemetry):
            path = Path(directory) / "model.log"
            path.write_text(log)
            self.assertEqual(tail.slot_evidence(path.parent, logs, 0), telemetry)
            for changed in [log.replace("cancel", "unknown"), log.replace("4863", "4780"), log + "n_gen = 4864"]:
                path.write_text(changed)
                with self.assertRaisesRegex(ValueError, "uncertain"):
                    tail.slot_evidence(path.parent, logs, 0)

    def test_cancellation_consumes_one_place_with_no_answer(self):
        jobs, _ = direct.jobs_for({"sample": fixture()[0]})
        job = jobs["sample.explanations"]
        audit = {"execution": False, "response_sha256": None, "status": "interrupted",
                 "request_sha256": digest(body(job["input"], schema=job["schema"]))}
        prefix = {str(i): {} for i in range(72)}
        block = SimpleNamespace(config={"seed": 437}, calls={**prefix, tail.STOP: audit},
                                campaign=SimpleNamespace(budget=base.Budget("pin"), ids=set()))
        tx = tail.Transactions(block)
        tx.calls = prefix
        with patch.object(base, "capture") as dispatch:
            with self.assertRaisesRegex(ValueError, "substitute"):
                tx.invoke(tail.STOP, job["input"])
            status, answer = tx.invoke(tail.STOP, job["input"], job["schema"])
            self.assertEqual((status, answer), ({"status": "interrupted", "scorable": False}, ""))
            with self.assertRaisesRegex(ValueError, "redispatch"):
                tx.invoke(tail.STOP, job["input"], job["schema"])
            with self.assertRaisesRegex(base.Pending, tail.NEXT):
                tx.invoke(tail.NEXT, jobs["sample.bindings"]["input"])
            dispatch.assert_not_called()

    def split(self, capacity):
        """Use the frozen fixture's full dispatch, receipt, ingest, resolution and replay paths."""
        fixture_case = fixtures.CampaignTests()
        self.addCleanup(fixture_case.doCleanups)
        fixture_case.setUp()
        c = fixture_case
        self.enterContext(patch.object(tail, "BLOCK", "matched"))
        self.enterContext(patch.dict(tail.CHECKPOINT, settled_calls=capacity))
        self.enterContext(patch.object(tail, "ready", side_effect=lambda _: healthy()))

        @contextmanager
        def watch(root, path, remaining):
            sample = {**healthy(), "hazard": None, "pid": c.pid + 1}
            path.write_text(json.dumps(sample) + "\n")
            yield

        def worker(block, earlier, live):
            folder = c.archive / tail.name_for(len(earlier))
            if live:
                (folder / "panel").mkdir(parents=True)
                save(folder / "launch.json", {"revision": c.revision, "identity": [c.boot, "test"]})
                save(folder / "started.json", {"epoch": time.time()})
            return folder / "panel"

        self.enterContext(patch.object(base, "safety", watch))
        self.enterContext(patch.object(tail, "worker", side_effect=worker))

        def empty():
            state = base.Campaign(c.archive, c.manifest, c.tokenizer)
            return tail.Historical(state, "matched", c.batches["matched"])

        return c, empty

    def test_multiple_servers_including_checkpoint_before_writer(self):
        c, empty = self.split(3)
        block = empty()
        pending = tail.segment(block, tail.PREFIX, True)
        self.assertEqual(pending, "sample.repair-01")
        self.assertEqual(c.dispatch.call_count, 3)
        self.assertFalse((c.archive / tail.name_for(2) / "panel/matched/004.attempt.json").exists())
        resumed = empty()
        self.assertEqual(tail.segment(resumed, tail.PREFIX, False), pending)
        earlier = [*tail.PREFIX, tail.name_for(2)]
        self.assertIsNone(tail.segment(resumed, earlier, True))
        result = resumed.study()
        self.assertEqual(resumed.campaign.budget.conditional, 1)
        self.assertEqual(result["records"]["sample"]["result"]["disposition"], "material_correction")
        check = empty()
        tail.segment(check, tail.PREFIX, False)
        self.assertIsNone(tail.segment(check, earlier, False))
        self.assertEqual(digest(check.study()), digest(result))
        self.assertEqual(c.dispatch.call_count, 4)

    def test_changed_checkpoint_refused_before_next_request(self):
        c, empty = self.split(1)
        label = tail.segment(empty(), tail.PREFIX, True)
        self.assertEqual(label, "sample.explanations")
        path = c.archive / tail.name_for(2) / "panel/checkpoint.json"
        save(path, {**read(path), "next_position": 1})
        with self.assertRaisesRegex(ValueError, "changed checkpoint"):
            tail.segment(empty(), tail.PREFIX, False)
        self.assertEqual(c.dispatch.call_count, 1)
