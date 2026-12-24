"""No server: exercise real request capture, parsing, accounting, recovery and replay with local fixtures."""
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read, save
from briefgen.runtime import process_identity, sha
from scripts import research_q8_diagnostic_baseline as diag, research_q8_diagnostic_ledger as ledger
from scripts import research_q8_direct as direct
from scripts.research_q8_capture import body, expected_text
from scripts.research_q8_inputs import offline_render
from scripts.research_q8_metrics import HOST_ZONE
from scripts.research_q8_scoring import evaluate
from test_q8_resolution import LOC, READING, fixture
from test_q8_telemetry import LOG


class LedgerTests(TestCase):
    def test_limits_apply_across_sessions_before_dispatch(self):
        for key in ("primary", "conditional"):
            with self.assertRaisesRegex(ValueError, "exhausted"):
                diag.Budget("pin", **{key: diag.LIMITS[key]}).authorize(key)
        with self.assertRaisesRegex(ValueError, "allowance"):
            diag.Budget("pin").authorize("retry")
        budget = diag.Budget("pin", session_seconds=48 * 3600 - 1000)
        budget.close({"start": 10, "end": 1010})
        with self.assertRaisesRegex(ValueError, "exhausted"):
            budget.authorize("primary")
        with self.assertRaises(ledger.StopCampaign):
            with diag.safety(None, None, 20):
                self.fail("unreachable")

    def test_resources(self):
        good = {"MemAvailable": 10 * 2**20, "SwapFree": 3 * 2**20, "oom_kill": 0, "total_mib": 24564,
                "used_mib": 23876, "temperature_c": 74, "free_bytes": 90 * 2**30}
        self.assertIsNone(ledger.hazard(good, good))
        for k, v in dict(MemAvailable=4096, SwapFree=4096, oom_kill=1, used_mib=24540, temperature_c=90,
                         free_bytes=0, VmSwap=2**21).items():
            self.assertTrue(ledger.hazard({**good, k: v}, good))


class CampaignTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.archive = self.root / "reviewer-v8"
        self.archive.mkdir()
        self.model = {"model": diag.MODEL}
        self.revision = "a" * 40
        self.boot = process_identity(os.getpid())[0]
        self.pid = 100
        self.names = []
        self.enterContext(patch.object(diag, "BLOCKS", {"matched": 1, "development": 1}))
        self.enterContext(patch.dict(diag.LIMITS, primary=6))
        self.enterContext(patch.dict("scripts.research_q8_scoring.COUNTS", {"synthetic": (0, 1, 0, 3)}))
        baseline = {"raw_ids": ["old"], "sessions": [{"start": 0, "end": 1, "pid": 999, "boot": self.boot,
                    "runtime_sha256": "old", "model_sha256": digest(self.model)}], "runs": {"install": "q8-install-1214-test"}}
        self.enterContext(patch.object(diag, "reference", return_value=baseline))
        self.enterContext(patch.object(diag, "read_session", return_value=self.model))
        self.enterContext(patch.object(diag, "check_mapping", return_value={"snapshots_sha256": diag.SHARDS}))
        self.enterContext(patch.object(diag, "session", self.server))
        self.enterContext(patch.object(diag, "safety", self.observer))
        self.enterContext(patch.object(diag.subprocess, "check_output", return_value=self.revision))
        self.enterContext(patch.object(ledger, "process_identity", return_value=[self.boot, "test"]))
        self.enterContext(patch.object(diag, "process_identity", side_effect=lambda pid: (
            process_identity(pid) if pid == os.getppid() else [self.boot, "test"])))
        self.enterContext(patch("builtins.print"))
        self.enterContext(patch("scripts.research_q8_capture.api", side_effect=self.api))
        self.dispatch = self.enterContext(patch("scripts.diagnose_reasoning.completion", side_effect=self.generate))
        self.tokenizer = SimpleNamespace(encode=lambda *a, **kw: SimpleNamespace(ids=self.ids))
        self.ids = [0, 128799, *([31] * 116), 128804, 128821]
        self.ids[30] = 128803
        users = {"sample": fixture()[0]}
        key = {"sample": {"expected": "material_correction", "subject": "scale"}}
        jobs, roles = direct.jobs_for(users)
        renders = {}
        for label, job in jobs.items():
            request = body(job["input"], schema=job["schema"])
            renders[label] = {**offline_render(self.tokenizer, request), "request_sha256": digest(request)}
        self.batches, self.manifest = {}, {"blocks": {}}
        for name in diag.BLOCKS:
            config = {"block": name, "stage": name, "suite": "synthetic", "seed": 437, "roles": roles,
                      "case_order": list(users), "arm": direct.ARM, "write_single": False, "citation_rereview": False,
                      "implementation": diag.implementation(), "messages_sha256": digest(users), "key_sha256": digest(key),
                      "protocol": diag.PROTOCOL, "qualification_credit": 0}
            self.batches[name] = config, users, key, jobs
            self.manifest["blocks"][name] = {"config": config, "order": list(jobs), "renders": renders}
        self.args = self.archive, self.names, self.tokenizer, self.manifest, self.batches

    def api(self, endpoint, path, data):
        return {"prompt": expected_text(data, False)} if path == "/apply-template" else {"tokens": self.ids}

    @contextmanager
    def observer(self, root, path, remaining):
        save(path, {"hazard": None, "temperature_c": 74, "used_mib": 23800, "MemAvailable": 2**23,
                    "free_bytes": 10**11})
        yield

    @contextmanager
    def server(self, root, out, model):
        out.mkdir()
        self.pid += 1
        save(out / "runtime.json", {"model": self.model, "pid": self.pid})
        save(out / "environment.json", {"revision": self.revision, "started_epoch": time.time(), "api_usd": 0,
                                        "boot": self.boot})
        save(out / "load.json", {"startup_seconds_including_weight_verification": 0.01})
        yield SimpleNamespace(out=out, endpoint=out, runtime_pid=self.pid, identity=self.model)

    def generate(self, folder, data, timeout):
        self.assertEqual(timeout, 4200)
        self.assertFalse(data["cache_prompt"])
        stamp = datetime.now(HOST_ZONE).strftime("%Y/%m/%d %H:%M:%S.%f")
        with (folder / "gpu-memory.csv").open("a") as stream:
            stream.write(f"{stamp},0,23800,24564\n")
        with (folder / "host-memory.jsonl").open("a") as stream:
            stream.write(json.dumps({"epoch": time.time(), "VmRSS": 8192, "VmSwap": 0,
                                     "SwapFree": 128, "SwapTotal": 128}) + "\n")
        call = self.dispatch.call_count
        with (folder / "model.log").open("a") as stream:
            stream.write(LOG.replace("task 0", f"task {call}"))
        finding = {"location": LOC, "source": "s1", "reason": "Wrong number.", "replacement": READING}
        findings = {1: [{**finding, "source_quote": READING}], 2: [{**finding, "replacement": "It read 50."}]}
        text = json.dumps({"basis": "Check the reading.", "findings": findings.get(call, []), "unresolved": []})
        if call == 4:
            self.assertEqual(len(data["messages"]), 3)
            text = json.dumps({"action": "edit", "justification": "Wrong number.", "replacement": READING})
        if call == 5:
            text = "{}"
        return {"id": f"new-{call}", "choices": [{"finish_reason": "stop", "message": {
            "content": text, "reasoning_content": "trace fixture"}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 100, "completion_tokens_details": {"reasoning_tokens": 50}},
            "timings": {"prompt_ms": 200.12, "predicted_ms": 800.45, "prompt_n": 120, "predicted_n": 100}}

    def launch(self):
        name = diag.PREFIX + (f"resume-{len(self.names)}-" if self.names else "") + self.revision[:7]
        folder = self.archive / name
        folder.mkdir()
        cmd = ["py", "-B", "-u", "-m", diag.MODULE, "--root", str(self.root), "--out", str(folder / "panel"),
               "--pin", digest(self.manifest)]
        if self.names:
            cmd.extend(["--previous", *self.names])
        self.names.append(name)
        pid = os.getppid()
        (folder / "worker.pid").write_text(str(pid))
        save(folder / "launch.json", {"cmd": cmd, "revision": self.revision, "pid": pid,
                                      "identity": process_identity(pid), "prior": "-"})
        save(folder / "started.json", {"cmd": cmd, "epoch": time.time(), "prior": "-"})
        code = 1
        try:
            result = diag.run(*self.args, out=folder / "panel")
            code = 0
            return result
        finally:
            save(folder / "ended.json", {"code": code, "epoch": time.time()})
            (folder / "exit-code").write_text(str(code))

    def test_first_attempts_conditional_writer_and_imperfect_record_do_not_stop_the_bank(self):
        studies = self.launch()
        self.assertEqual(self.dispatch.call_count, 7)
        self.assertEqual(digest(studies), digest(diag.run(*self.args)))
        self.assertEqual(self.dispatch.call_count, 7)
        self.assertNotIn("trace fixture", json.dumps(studies))
        self.assertEqual(studies["matched"]["records"]["sample"]["result"]["edits"][LOC]["method"], "writer")
        study = studies["development"]
        row = study["records"]["sample"]
        self.assertEqual(row["result"]["disposition"], "incomplete")
        grade = {"record_sha256": digest(row), "premises": False, "evidence": False, "compatible": True,
                 "unnecessary": False, "basis": "Missing answer.", "edits": {}, "objections": {},
                 "educational": False, "faithful": False, "auxiliary_errors": [],
                 "roles": {r: {"science": "incomplete", "basis": "Fixture."} for r in row["roles"]}}
        result = evaluate(study, *self.batches["development"][1:3],
                          {"grader": "test", "study_sha256": digest(study), "reviews": {"sample": grade}})
        self.assertNotIn("clean", result)
        self.assertFalse(result["all_strict"])
        self.assertEqual(result["qualification_credit"], 0)
        budget = study["segments"][-1]["budget_after"]
        self.assertEqual((budget["primary"], budget["conditional"], budget["prompt_tokens"]), (6, 1, 840))
        with self.assertRaisesRegex(ValueError, "termination"):
            self.launch()
        self.assertEqual(self.dispatch.call_count, 7)

    def interrupt(self, suffix):
        def pause(path, data):
            ledger.first_write(path, data)
            if path.name == "002." + suffix + ".json":
                raise KeyboardInterrupt
        with patch.object(diag, "first_write", side_effect=pause), self.assertRaises(KeyboardInterrupt):
            self.launch()

    def test_resume_never_repeats_completed_calls_and_detects_posthoc_changes(self):
        self.interrupt("receipt")
        self.assertEqual(self.dispatch.call_count, 2)
        folder = self.archive / self.names[0] / "panel/matched"
        fingerprint = sha(folder / "002.receipt.json")
        studies = self.launch()
        self.assertEqual(self.dispatch.call_count, 7)
        self.assertEqual(len(studies["matched"]["segments"]), 2)
        self.assertEqual(sha(folder / "002.receipt.json"), fingerprint)
        self.assertEqual(digest(studies), digest(diag.run(*self.args)))
        path = folder / "sample.explanations.response.json"
        data = read(path)
        data["id"] = "different"
        save(path, data)
        with self.assertRaisesRegex(ValueError, "receipt changed"):
            diag.run(*self.args)
        self.assertEqual(self.dispatch.call_count, 7)

    def test_ambiguous_attempt_blocks_redispatch(self):
        self.interrupt("attempt")
        with self.assertRaisesRegex(ValueError, "interrupted first attempt"):
            self.launch()
        self.assertEqual(self.dispatch.call_count, 1)

    def test_unauthorized_call_and_changed_settings(self):
        inventory = self.manifest["blocks"]["matched"]
        job = next(iter(self.batches["matched"][3].values()))
        request = body(job["input"], schema=job["schema"])
        for label in ("sample.extract", "citation-sample.bindings", "other.repair-01", "sample.recorded_facts"):
            with self.assertRaisesRegex(ValueError, "unauthorized"):
                ledger.authorize(inventory, 3, label, request, self.tokenizer)
        with self.assertRaisesRegex(ValueError, "settings"):
            ledger.authorize(inventory, 0, inventory["order"][0], {**request, "seed": 12}, self.tokenizer)
