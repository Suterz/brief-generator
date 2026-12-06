from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.contracts import save
from briefgen.runtime import ModelResponseError
from scripts.probe_focused_review import checked_call


class FocusedRetryTests(unittest.TestCase):
    def test_initial_contract_failure_preserves_raw_analysis_for_the_retry(self):
        with TemporaryDirectory() as folder:
            raw = Path(folder) / "first.response.json"
            save(raw, {"choices": [{"message": {"content": '{"verdict":"unsupported"'}}]})
            seen = []

            def call(name, skill, packet, schema, tokens):
                seen.append((name, packet))
                if name == "first":
                    raise ModelResponseError("unterminated JSON", raw)
                return {"verdict": "unsupported"}

            receipt = {}
            name, result = checked_call(call, "first", None, {"claim": "text"}, {}, 500,
                                        lambda packet, reply: None, receipt)
            self.assertEqual(name, "first-contract")
            self.assertEqual(result["verdict"], "unsupported")
            self.assertIn("unsupported", seen[1][1]["contract_correction"]["previous_response"])
            self.assertEqual(receipt["contract_retries"][0]["raw_response"], raw.name)

    def test_checkpoint_errors_are_not_model_corrections(self):
        seen = []

        def call(name, *args):
            seen.append(name)
            raise ValueError("checkpoint inputs changed")

        with self.assertRaisesRegex(ValueError, "checkpoint"):
            checked_call(call, "first", None, {}, {}, 500, None, {})
        self.assertEqual(seen, ["first"])
