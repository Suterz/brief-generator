from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import canonical, read
from scripts import fetch_deepseek_1214 as fetch
from scripts import research_q8_capture as native


class PackageTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.data = b"GGUF123456"
        self.item = {"path": "Q8_0/test.gguf", "size": len(self.data),
                     "lfs": {"oid": sha256(self.data).hexdigest()}}
        self.file = self.folder / "test.gguf"
        self.partial = self.file.with_suffix(".gguf.part")

    def test_nine_shards_include_the_native_lookup(self):
        self.assertEqual(sum(row["size"] for row in fetch.FILES), 514_520_947_494)
        self.assertEqual(len(fetch.FILES), 9)
        self.assertEqual(fetch.FILES[7]["size"], 208_902_215_392)
        self.assertEqual(fetch.FILES[7]["lfs"]["oid"],
                         "0028dae06aef88321440d5177aee668f07075ab3b271984696aada010c3e0f02")
        self.assertIn("Q8_0-00008-of-00009.gguf", fetch.FILES[7]["path"])

    @patch("builtins.print")
    def test_resume_accounts_for_partial_bytes_and_publishes_one_copy(self, _):
        self.partial.write_bytes(self.data[:4])
        inode = self.partial.stat().st_ino
        with patch.object(fetch.shutil, "disk_usage", return_value=SimpleNamespace(free=fetch.RESERVE + 6)):
            fetch.check_space(self.folder, [self.item])
            with patch.object(fetch, "CHUNK", 4), patch.object(fetch, "byte_range",
                      side_effect=[BytesIO(self.data[4:8]), BytesIO(self.data[8:])]) as req:
                receipt = fetch.download(self.folder, self.item)
                self.assertEqual([r.args[1:] for r in req.call_args_list], [(4, 7), (8, 9)])
                self.assertEqual(receipt, fetch.download(self.folder, self.item))
        self.assertFalse(self.partial.exists())
        self.assertEqual(self.file.read_bytes(), self.data)
        self.assertEqual(self.file.stat().st_ino, inode)
        self.assertEqual(receipt, fetch.snapshot(self.file))

    def test_fail_closed_on_space_hash_and_link_ambiguity(self):
        with patch.object(fetch.shutil, "disk_usage", return_value=SimpleNamespace(free=fetch.RESERVE + 9)):
            with self.assertRaisesRegex(ValueError, "80 GB"):
                fetch.check_space(self.folder, [self.item])
        self.partial.write_bytes(b"bad!" + self.data[4:])
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            fetch.download(self.folder, self.item)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.partial.read_bytes()[:4], b"bad!")
        self.file.symlink_to(self.partial)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            fetch.check_space(self.folder, [self.item])

    def test_reject_full_or_misaligned_range_before_writing(self):
        for code, header in [(200, None), (206, "bytes 1-4/10"), (206, "bytes 0-3/12")]:
            response = BytesIO(b"ignored")
            response.status = code
            response.headers = {"Content-Range": header}
            with patch.object(fetch, "urlopen", return_value=response), self.assertRaisesRegex(ValueError, "range"):
                fetch.byte_range(self.item, 0, 3)
            self.assertTrue(response.closed)


class CaptureTests(TestCase):
    messages = [{"role": "system", "content": "Keep the text."}, {"role": "user", "content": "Test."}]
    schema = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}

    @staticmethod
    def template(call, path, data):
        if path == "/apply-template":
            return {"prompt": native.expected_text(data, data.get("reasoning_effort") == "none")}
        return {"tokens": [0, 128799, 17, 128803, 16, 128804, 128822 if data["content"].endswith("</think>") else 128821]}

    def test_extraction_disables_reasoning_for_one_request(self):
        with TemporaryDirectory() as tmp, patch.object(native, "api", side_effect=self.template) as api:
            call = SimpleNamespace(endpoint="local", out=Path(tmp), identity={"model": fetch.MODEL})
            native.probe_modes(call)
            start, off, end = read(call.out / "native-probes.json")
            self.assertEqual(start, end)
            self.assertNotIn("reasoning_effort", start["request"])
            self.assertEqual(off["request"]["chat_template_kwargs"], {"enable_thinking": False})
            self.assertTrue(off["preflight"]["prompt"].endswith("<｜Assistant｜></think>"))
            self.assertNotIn("Reasoning Effort:", off["preflight"]["prompt"])
            self.assertIn("## Response Format:", off["preflight"]["prompt"])
            response = {"choices": [{"finish_reason": "stop", "message": {"content": '{"text":"Test."}'}}],
                        "usage": {"prompt_tokens": 7, "completion_tokens": 6}}
            with patch("scripts.diagnose_reasoning.completion", return_value=response) as completion, \
                    patch("builtins.print"):
                record = native.capture(call, "x", self.messages, schema=self.schema, extraction=True)
            self.assertTrue(record["scorable"])
            self.assertEqual(record["reasoning_state"], "disabled")
            preflight_body = api.call_args_list[-2].args[2]
            self.assertEqual(preflight_body["messages"], self.messages)
            self.assertEqual(preflight_body["reasoning_effort"], "none")
            self.assertEqual(completion.call_args.args[1], preflight_body)
            self.assertEqual((call.out / "x.request-wire.json").read_bytes(), canonical(preflight_body))
            with self.assertRaisesRegex(ValueError, "reuse"):
                native.capture(call, "x", self.messages, schema=self.schema, extraction=True)

    def test_missing_trace_cache_cap_and_contaminated_extraction_are_distinct(self):
        ready = {"rendered_tokens": 5, "completion_limit": 13800}
        row = {"status": "complete", "finish_reason": "stop", "reasoning_tokens": 75,
               "reasoning_chars": 280, "final_chars": 12, "usage": {"prompt_tokens": 5, "completion_tokens": 81}}
        self.assertTrue(native.assess(row, ready, False, "ok")["scorable"])
        self.assertFalse(native.assess(row, ready, True, "ok")["scorable"])
        self.assertFalse(native.assess(row, ready, False, "answer</think>")["scorable"])
        for change in ({"reasoning_tokens": None}, {"reasoning_tokens": 11999},
                       {"finish_reason": "length"}, {"usage": {"prompt_tokens": 4, "completion_tokens": 81}},
                       {"usage": {**row["usage"], "prompt_tokens_details": {"cached_tokens": 3}}}):
            self.assertFalse(native.assess({**row, **change}, ready, False, "ok")["scorable"])

    def test_effort_override_changes_only_the_native_directive(self):
        options = {"schema": self.schema, "seed": 1437}
        base = native.body(self.messages, **options)
        high = native.body(self.messages, **options, effort=75)
        self.assertEqual(high, {**base, "reasoning_effort": "high"})
        self.assertEqual(native.expected_text(high, False), native.expected_text(base, False).replace(
            "Reasoning Effort: 50", "Reasoning Effort: 75", 1))
        with patch.object(native, "api", side_effect=self.template):
            call = SimpleNamespace(endpoint="local")
            ready = native.rendered(call, high, False)
            native.check_render(ready, high, False)
            self.assertEqual(ready["rendered_reasoning_effort"], 75)
            with self.assertRaisesRegex(ValueError, "prompt"):
                native.check_render(ready, base, False)
            with self.assertRaisesRegex(ValueError, "prompt"):
                native.check_render({**ready, "rendered_reasoning_effort": 50}, high, False)
        for change in ({"effort": 100}, {"effort": 75, "extraction": True}):
            with self.assertRaisesRegex(ValueError, "effort"):
                native.body(self.messages, schema=self.schema, **change)
        for change in ({"reasoning_effort": "none"}, {"chat_template_kwargs": {"reasoning_effort": "low"}}):
            with self.assertRaisesRegex(ValueError, "controls"):
                native.expected_text({**high, **change}, False)

    def test_ignored_effort_is_preserved_as_preflight_failure_without_inference(self):
        def dropped_override(call, path, data):
            return self.template(call, path, {k: v for k, v in data.items() if k != "reasoning_effort"})

        with TemporaryDirectory() as tmp, patch.object(native, "api", side_effect=dropped_override), \
                patch.object(native, "transact_request") as submit, patch("builtins.print"):
            call = SimpleNamespace(endpoint="local", out=Path(tmp))
            status = native.capture(call, "effort", self.messages, effort=75)
            self.assertEqual(status["status"], "preflight_failure")
            self.assertFalse(status["scorable"])
            self.assertEqual(read(call.out / "effort.request-wire.json")["reasoning_effort"], "high")
            self.assertEqual(read(call.out / "effort.preflight.json")["rendered_reasoning_effort"], 50)
            submit.assert_not_called()

    def test_temperature_control_is_independent_of_effort_and_extraction(self):
        options = {"schema": self.schema, "seed": 1437}
        control = native.body(self.messages, **options)
        trial = native.body(self.messages, **options, temperature=0.7)
        self.assertEqual(control["temperature"], 1.0)
        self.assertEqual(trial, {**control, "temperature": 0.7})
        self.assertEqual(native.expected_text(control, False), native.expected_text(trial, False))
        for change in ({"temperature": 0.7, "effort": 75}, {"temperature": 0.7, "extraction": True},
                       {"temperature": 0}, {"temperature": 0.75}):
            with self.assertRaisesRegex(ValueError, "temperature"):
                native.body(self.messages, schema=self.schema, **change)

    def test_preflight_refuses_wrong_token_boundaries_or_changed_premises(self):
        request = native.body(self.messages)
        call = SimpleNamespace(endpoint="local")
        with patch.object(native, "api", side_effect=self.template):
            ready = native.rendered(call, request, False)
        native.check_render(ready, request, False)
        with self.assertRaisesRegex(ValueError, "boundary"):
            native.check_render({**ready, "token_ids": ready["token_ids"][:-1] + [128822]}, request, False)
        with self.assertRaisesRegex(ValueError, "prompt"):
            native.check_render({**ready, "prompt": ready["prompt"].replace("Test.", "T.")}, request, False)
        with self.assertRaisesRegex(ValueError, "tokenization"):
            native.check_render(ready, request, False, {"token_ids": [1, 2]})
