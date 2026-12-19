import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import canonical, digest, read, save
from scripts.diagnose_reasoning import ordered_request
from scripts.fetch_deepseek_1214 import MODEL
from scripts.research_q8_audit import audit_call, completion_counts, ordered_control
from scripts.research_q8_capture import body, capture, expected_text
from scripts.research_q8_comparison import CASES, TARGETS, score_one


class ReplayTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.msg = [{"role": "system", "content": "Check."}, {"role": "user", "content": "One packet."}]
        self.model = {"model": MODEL}
        self.toks = [0, 128799, 15, 128803, 17, 128804, 128821]

    def make_call(self, *, cap=False):
        def api(endpoint, path, data):
            if path == "/apply-template":
                return {"prompt": expected_text(data, False)}
            return {"tokens": self.toks}

        response = {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "Answer.",
                                                                         "reasoning_content": "trace fixture"}}],
                    "id": "unique", "usage": {"prompt_tokens": len(self.toks), "completion_tokens": 12019 if cap else 8,
                                              "completion_tokens_details": {"reasoning_tokens": 12000 if cap else 5}}}
        call = SimpleNamespace(out=self.folder, endpoint="test", identity=self.model)
        with patch("scripts.research_q8_capture.api", side_effect=api), \
                patch("scripts.diagnose_reasoning.completion", return_value=response), patch("builtins.print"):
            capture(call, "one", self.msg)

    def test_audit_uses_actual_token_vector_even_when_lengths_agree(self):
        self.make_call()
        tok = SimpleNamespace(encode=lambda *a, **kw: SimpleNamespace(ids=self.toks))
        record = audit_call(self.folder, "one", body(self.msg), self.model, tokenizer=tok)
        self.assertTrue(record["execution"])
        self.assertNotIn("trace fixture", json.dumps(record))
        self.toks[2] = 16
        with self.assertRaisesRegex(ValueError, "tokenization"):
            audit_call(self.folder, "one", body(self.msg), self.model, tokenizer=tok)
        with self.assertRaisesRegex(ValueError, "wire"):
            audit_call(self.folder, "one", body(self.msg, seed=1437), self.model)

    def test_order_experiment_control_needs_exact_schema_order_and_wire_fingerprint(self):
        path = self.folder / "old.request-wire.json"
        model = {"model": "deepseek-q8"}
        request = body(self.msg, schema={"type": "object", "properties": {"findings": {}, "results": {}}})
        saved = json.loads(canonical(request))
        data = {"response_format": saved.pop("response_format"), **saved}
        wire = ordered_request(data)
        path.write_bytes(wire)
        self.assertEqual(ordered_control(path, request, model),
                         digest({"model": model, "ordered_request": wire.decode()}))
        with self.assertRaisesRegex(ValueError, "reference schema"):
            ordered_control(path, request, self.model)
        data["response_format"]["json_schema"]["schema"]["properties"] = {"results": {}, "findings": {}}
        self.assertEqual(digest(data), digest(request))
        path.write_bytes(ordered_request(data))
        with self.assertRaisesRegex(ValueError, "reference schema"):
            ordered_control(path, request, model)

    def test_disabled_thinking_uses_no_generated_closing_marker_and_exposes_unexplained_tokens(self):
        def encode(text, *, add_special_tokens):
            self.assertFalse(add_special_tokens)
            tokens = {"{}": 1, "```json\n{}\n```<｜end▁of▁sentence｜>": 6,
                      "</think>{}<｜end▁of▁sentence｜>": 3, "trace fixture": 2}
            return SimpleNamespace(ids=range(tokens[text]))

        tokenizer = SimpleNamespace(encode=encode)
        message = {"content": "{}"}
        response = {"choices": [{"message": message}], "usage": {"completion_tokens": 6}}
        counts = completion_counts(tokenizer, response, schema=True, thinking=False)
        self.assertEqual((counts["reasoning"], counts["framing"], counts["difference"]), (0, 5, 0))
        response["usage"]["completion_tokens"] += 500
        self.assertEqual(completion_counts(tokenizer, response, schema=True, thinking=False)["difference"], 500)
        message["reasoning_content"] = "trace fixture"
        response["usage"]["completion_tokens"] = 5
        counts = completion_counts(tokenizer, response, schema=False, thinking=True)
        self.assertEqual((counts["reasoning"], counts["framing"], counts["difference"]), (2, 2, 0))
        self.assertNotIn("trace fixture", json.dumps(counts))

    def test_cap_stays_incomplete_even_with_a_final_and_natural_stop(self):
        self.make_call(cap=True)
        actual = audit_call(self.folder, "one", body(self.msg), self.model)
        self.assertFalse(actual["execution"])
        self.assertEqual(actual["reasoning_state"], "cap-or-near-cap")
        path = self.folder / "one.verification.json"
        save(path, {**read(path), "scorable": True})
        with self.assertRaisesRegex(ValueError, "execution classification"):
            audit_call(self.folder, "one", body(self.msg), self.model)

    def test_changed_raw_response_is_detected(self):
        self.make_call()
        path = self.folder / "one.response.json"
        response = read(path)
        response["choices"][0]["finish_reason"] = "length"
        save(path, response)
        with self.assertRaisesRegex(ValueError, "raw response"):
            audit_call(self.folder, "one", body(self.msg), self.model)

    def test_correct_judgment_can_fail_evidence_repair_or_protocol(self):
        case = CASES[1]
        task = {"verified": True, "findings": [{"kind": "material_correction", "location": TARGETS[case],
                                               "replacement": "A correction."}]}
        row = {"task": task, "audit": {"execution": True, "response_sha256": "response", "contract": "pass"}}
        grade = {"science": "correct", "judgment": "material_correction", "locations": [TARGETS[case]],
                 "premises": True, "evidence": True, "compatible": True, "unnecessary": False,
                 "repair": "sufficient", "response_sha256": "response", "basis": "Independent assessment."}
        self.assertTrue(score_one(case, row, grade)["strict"])
        for change in ({"repair": "editorial"}, {"compatible": False}, {"locations": ["another"]},
                       {"unnecessary": True}, {"evidence": False}, {"premises": False}, {"repair": "insufficient"}):
            result = score_one(case, row, {**grade, **change})
            self.assertTrue(result["science"])
            self.assertFalse(result["strict"])
        task["verified"] = False
        self.assertFalse(score_one(case, row, grade)["strict"])
        with self.assertRaisesRegex(ValueError, "response mismatch"):
            score_one(case, row, {**grade, "response_sha256": "different answer"})
        row["audit"]["execution"] = False
        with self.assertRaisesRegex(ValueError, "failed execution"):
            score_one(case, row, grade)
