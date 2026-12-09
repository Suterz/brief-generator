from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import save
from briefgen.runtime import sha
from scripts.research_benchmark import make_bundle
from scripts.research_capacity import development_cases
from scripts.research_focused_review import utilization_summary
from scripts.research_holistic import (
    complete_capture, messages_for, pinned_identity, preflight, utilization, verify_replay, whole_packet,
)


class HolisticResearchTests(TestCase):
    def test_capacity_refuses_non_development_split_before_opening_packets(self):
        with TemporaryDirectory() as root:
            path = Path(root)
            save(path / "commitment.json", {"split": "holdout"})
            with self.assertRaisesRegex(ValueError, "only use the frozen development split"):
                development_cases(path, {})

    def test_explicit_effort_must_be_present_in_the_native_render(self):
        messages = [{"role": "user", "content": "Whole brief."}]
        client = SimpleNamespace(endpoint="test")
        for effort, should_pass in ((50, True), (75, False)):
            prompt = f"Reasoning Effort: {effort} (range 1-100)\nWhole brief.<think>"
            with patch("scripts.research_holistic.api", side_effect=[{"prompt": prompt}, {"tokens": [1, 2]}]):
                if should_pass:
                    self.assertEqual(
                        preflight(client, "deepseek", messages, 18432, reasoning_effort="low")[
                            "rendered_reasoning_effort"], 50)
                else:
                    with self.assertRaisesRegex(ValueError, "did not honor"):
                        preflight(client, "deepseek", messages, 18432, reasoning_effort="low")

    def test_capacity_pressure_is_independent_of_reasoning_and_completion_pressure(self):
        ready = {"effective_context": 18432, "rendered_tokens": 6404,
                 "completion_limit": 9800, "reserved_headroom": 2228}
        receipt = {"status": "complete", "scorable": False, "reasoning_tokens": 8000,
                   "usage": {"prompt_tokens": 6404, "completion_tokens": 8170}}
        record = utilization(receipt, ready, 8000)
        result = utilization_summary({"brief-01": {**receipt, "utilization": record}})
        self.assertEqual(result["reasoning_near_limit"], 1)
        self.assertEqual(result["completion_near_limit"], 0)
        self.assertEqual(result["minimum_reserved_headroom"], 2228)
        self.assertEqual(record["generated_minus_reasoning_tokens"], 170)

    def test_pin_resolves_repository_subdirectory_but_requires_exact_local_hash(self):
        with TemporaryDirectory() as root:
            path = Path(root)
            weights = path / "model.gguf"
            weights.write_bytes(b"pinned fixture")
            (path / "verified").touch()
            key = f"UD-IQ4_XS/{weights.name}"
            save(path / "pinned-files.json",
                 {"revision": "frozen", "files": [{"path": key, "lfs": {"oid": sha(weights)}}]})
            self.assertEqual(pinned_identity(weights)["shards"][key], sha(weights))
            weights.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "do not match"):
                pinned_identity(weights)

    def test_replay_rejects_equal_packet_with_different_model_facing_order(self):
        with TemporaryDirectory() as root:
            path = Path(root)
            packet = {"scope": "complete", "excerpt": "frozen"}
            save(path / "packets.json", {"brief-01": packet})
            save(path / "brief-01.input.json", {"request": {"messages": messages_for(packet)}})
            verify_replay(path, {"brief-01": packet})
            with self.assertRaisesRegex(ValueError, "model-facing messages"):
                verify_replay(path, {"brief-01": {"excerpt": "frozen", "scope": "complete"}})

    def test_citation_pair_has_identical_wording_but_distinct_authorization(self):
        row = ("local-transit", "citation", "When does the service end?",
               "The route card lists the stops.", "The last service departs at dusk.",
               "The last service departs at dusk.", "Only the timetable contains the last departure.")
        with TemporaryDirectory() as root:
            path = Path(root)
            good = whole_packet(make_bundle(path / "good", row, True))
            flawed = whole_packet(make_bundle(path / "flawed", row, False))
        self.assertEqual(good["retained_excerpts"], flawed["retained_excerpts"])
        self.assertEqual(good["complete_brief"]["conclusion"], flawed["complete_brief"]["conclusion"])
        self.assertEqual(good["citation_map"]["facts/f2"]["direct"], ["s2"])
        self.assertEqual(flawed["citation_map"]["facts/f2"]["direct"], ["s1"])
        self.assertNotIn("s2", flawed["citation_map"]["conclusion[0]"]["direct"])

    def test_valid_transport_requires_reasoning_and_full_input_and_output(self):
        ready = {"rendered_tokens": 1000, "completion_limit": 7300}
        receipt = {"status": "complete", "finish_reason": "stop", "reasoning_chars": 50,
                   "final_chars": 30, "reasoning_tokens": 90,
                   "usage": {"prompt_tokens": 1001, "completion_tokens": 110}}
        self.assertTrue(complete_capture(receipt, ready, "deepseek"))
        self.assertFalse(complete_capture({**receipt, "reasoning_chars": 0}, ready, "deepseek"))
        self.assertFalse(complete_capture({**receipt, "server_truncated": True}, ready, "deepseek"))
