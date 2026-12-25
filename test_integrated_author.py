from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.semantic import packet_for
from scripts.research_benchmark import make_bundle
from scripts.research_integrated_author import recover, request, variant
from test_q8_resolution import READING


class AuthorInputTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "brief"
        self.bundle = make_bundle(self.path, ("scale", "fact", "What did it read?", READING, READING,
                                              "It read 25.", "The original reading."), True)
        self.packet = packet_for(self.path, self.bundle["request"], self.bundle["assignment"], self.bundle["evidence"])

    def test_control_preserves_all_evidence_and_deduplicates_empty_summaries(self):
        control = request(self.packet, "control")
        self.assertEqual(control, request(self.packet, "summary"))
        self.packet["support_notes"] = [{"claim": "The scale read 25."}]
        self.packet["research_open_gaps"] = ["The instrument model is unknown."]
        before = deepcopy(self.packet)
        change = request(self.packet, "summary")
        self.assertEqual(json.loads(change["messages"][1]["content"]), {**before, "support_notes": []})
        self.assertEqual(change["response_format"], control["response_format"])
        self.assertEqual(self.packet, before)

    def test_neighbors_are_preserved_outside_the_authorized_span(self):
        row = self.packet["passages"][0]
        row["before_quote"], row["after_quote"] = "Adjacent text.", "Later correction."
        treatment = variant(self.packet, "context")
        self.assertEqual(treatment["passages"][0]["quote"], READING)
        navigation = treatment.pop("navigation_only")
        for excerpt in treatment["passages"]:
            self.assertNotIn("after_quote", excerpt)
            self.assertNotIn("before_quote", excerpt)
            excerpt.update(navigation[excerpt["id"]])
        self.assertEqual(self.packet, treatment)
        a, b = request(self.packet, "control"), request(self.packet, "context")
        self.assertNotEqual(a["messages"][1], b["messages"][1])
        del a["messages"][1], b["messages"][1]
        self.assertEqual(a, b)

    def test_numbered_output_rebinds_without_an_answer_key(self):
        content = deepcopy(self.bundle["brief"]["content"])
        del content["introduction"]["id"], content["introduction"]["requires"]
        for step in [*content["steps"], content["conclusion"]]:
            step.pop("id")
            step["requires_steps"] = [0 if k == "intro" else 1 for k in step.pop("requires")]
        result = recover(self.bundle, self.path / "retrieval", self.packet, json.dumps(content))
        self.assertEqual(self.bundle, result)
        different = deepcopy(self.packet)
        different["passages"][0]["quote"] = "A different record."
        with self.assertRaisesRegex(ValueError, "verified sources"):
            recover(self.bundle, self.path / "retrieval", different, json.dumps(content))
        repeated = deepcopy(content)
        repeated["facts"].append(repeated["facts"][0])
        with self.assertRaisesRegex(ValueError, "silent normalization"):
            recover(self.bundle, self.path / "retrieval", self.packet, json.dumps(repeated))
        content["facts"][0]["evidence_ids"] = ["unknown"]
        with self.assertRaises(ValueError):
            recover(self.bundle, self.path / "retrieval", self.packet, json.dumps(content))
