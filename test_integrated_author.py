from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from briefgen.contracts import digest
from briefgen.semantic import packet_for
from scripts.research_benchmark import make_bundle
from scripts.research_integrated_author import STUDIES, generation, order, recover, request, variant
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

    def numbered(self):
        content = deepcopy(self.bundle["brief"]["content"])
        del content["introduction"]["id"], content["introduction"]["requires"]
        for step in [*content["steps"], content["conclusion"]]:
            step.pop("id")
            step["requires_steps"] = [0 if k == "intro" else 1 for k in step.pop("requires")]
        return content

    def test_schema_integer_ordinals_and_non_integral_references(self):
        inputs = self.bundle, self.path / "retrieval", self.packet
        content = self.numbered()
        content["conclusion"]["requires_steps"] = [0.0]
        result = generation(inputs, json.dumps(content), execution=True)
        self.assertEqual(result["bundle"]["brief"]["content"]["conclusion"]["requires"], ["intro"])
        for number in (0.1, False, 10):
            content["conclusion"]["requires_steps"] = [number]
            self.assertFalse(generation(inputs, json.dumps(content), execution=True)["recovered"])

    def test_first_draft_with_rounded_calculation_is_kept_as_a_failure(self):
        inputs = self.bundle, self.path / "retrieval", self.packet
        content = self.numbered()
        content["derivations"] = [{"id": "calc-1", "operands": ["s1"], "expression": "1/3", "result": "0.333"}]
        self.assertIn("exact value is 1/3", generation(inputs, json.dumps(content), execution=True)["error"])
        content["derivations"][0]["result"] = "1/3"
        self.assertTrue(generation(inputs, json.dumps(content), execution=True)["recovered"])

    def test_web_draft_permits_explicit_rounded_powers_and_checks_their_values(self):
        inputs = self.bundle, self.path / "retrieval", self.packet
        content = self.numbered()
        for text, good in (("≈758.6", True), ("≈ 7.6e2", True), ("≈758.5", False),
                           ("758.6", False), ("≈7.6e2 times", False)):
            with self.subTest(result=text):
                content["derivations"] = [{"id": "calc-1", "operands": ["s1"],
                                           "expression": "10^(1.44*2)", "result": text}]
                record = generation(inputs, json.dumps(content), execution=True)
                self.assertEqual(record["recovered"], good)
                if good:
                    self.assertEqual(record["bundle"]["brief"]["content"]["derivations"], content["derivations"])

    def test_numbered_output_rebinds_without_an_answer_key(self):
        content = self.numbered()
        result = recover(self.bundle, self.path / "retrieval", self.packet, json.dumps(content))
        self.assertEqual(self.bundle, result)
        inputs = self.bundle, self.path / "retrieval", self.packet
        report = generation(inputs, json.dumps(content), execution=True)
        self.assertEqual(report["bundle_sha256"], digest(self.bundle))
        self.assertFalse(report["release"])
        for text, execution in ((json.dumps(content), False), ("{}", True), ("{", True)):
            bad = generation(inputs, text, execution=execution)
            self.assertFalse(bad["recovered"])
            self.assertEqual(bad["final_sha256"], digest(text))
            self.assertNotIn("bundle", bad)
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

    def test_order_pairs_arms_and_shares_identical_controls(self):
        pairs = {}
        for arm, topics in STUDIES.items():
            for topic in topics:
                same = arm == "summary" and topic in {"16", "28"}
                pairs[f"{arm}/{topic}"] = {"control": topic, "treatment": topic if same else arm + topic, "same": same}
        jobs = list(order(pairs))
        self.assertEqual((len(jobs), len({job[2] for job in jobs})), (17, 17))
        self.assertEqual([(k, arm) for k, arm, _ in jobs if k in {"16", "28"}],
                         [("16", "control"), ("28", "control"), ("28", "context")])
        self.assertEqual([arm for _, arm, _ in jobs[:4]], ["control", "summary", "summary", "control"])
        pairs["summary/05"]["treatment"] = "02"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            list(order(pairs))
