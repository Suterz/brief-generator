import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest
from scripts.research_benchmark import make_bundle
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_q8_inputs import COUNTS, PINS, check_packet, cohort, integrated, parsed, primary
from scripts.research_q8_json_roles import schema_for
from scripts.research_q8_single_brief import task_plan


class FrozenInputTests(TestCase):
    def setUp(self):
        data = ("museum", "citation", "Which label records the size?", "The long label lists the artist.",
                "The frame is one meter tall.", "The frame is one meter tall.", "Only the second label gives size.")
        with TemporaryDirectory() as tmp:
            self.packet = whole_packet(make_bundle(Path(tmp) / "test", data, False))
        self.user = messages_for(self.packet)[1]

    def test_independent_key_and_unrelated_source_cannot_enter_a_packet(self):
        self.assertEqual(check_packet(self.user), self.packet)
        for change in ("missing objective", "label", "foreign", "unmapped", "ambiguous"):
            altered = copy.deepcopy(self.packet)
            if change == "missing objective":
                altered["original_request"]["objective"] = ""
            if change == "label":
                altered["expected"] = "citation_repair"
            if change == "foreign":
                altered["citation_map"]["facts/f1"]["direct"].append("foreign-reference")
            if change == "unmapped":
                del altered["citation_map"]["conclusion[0]"]
            if change == "ambiguous":
                altered["retained_excerpts"].append(altered["retained_excerpts"][0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_packet(messages_for(altered)[1])
        with self.assertRaisesRegex(ValueError, "unknown research suite"):
            cohort(Path("/absent"), "other")

    def test_message_order_and_prompt_guard(self):
        users = {"hidden-label": self.user}
        original, _ = task_plan(users)
        with patch.dict(PINS, {"fixture": (digest(users), None, digest(original))}), \
                patch.dict(COUNTS, {"fixture": (0, 0, 1, 3)}):
            jobs, assigned = primary("fixture", "A", users)
            self.assertEqual(assigned["hidden-label"], ["recorded_facts", "explanations", "bindings"])
            for job in jobs.values():
                self.assertEqual(job["input"][1:], [self.user])
                self.assertNotIn("hidden-label", str(job))
            # Same parsed JSON, different actual model prompt.
            reordered = {"hidden-label": {**self.user, "content": json.dumps(self.packet, sort_keys=True)}}
            self.assertEqual(json.loads(reordered["hidden-label"]["content"]), self.packet)
            with self.assertRaisesRegex(ValueError, "inventory"):
                primary("fixture", "A", reordered)

    def test_original_b_retains_observations_and_required_contrast(self):
        users = {"one": self.user}
        jobs, _ = integrated(users, reference_37d9bf9=True)
        role = "recorded_facts"
        job = jobs[f"one.{role}"]
        self.assertIn("binding_observations", job["schema"]["properties"])
        self.assertNotIn("missing_bindings", job["schema"]["properties"])
        data = {"checks": [{"location": loc, "sources": ["s1"], "basis": "Catalog scope."}
                           for loc in ("facts/f1", "facts/f2")],
                "summary": "No contradiction.", "findings": [], "unresolved": [],
                "binding_observations": [{"location": "facts/f2", "source": "s2",
                                          "source_quote": "one meter tall", "reason": "Second label gives size."}]}
        status = {"status": "complete", "scorable": True}
        self.assertTrue(parsed("B", role, job, status, json.dumps(data))["verified"])
        data["binding_observations"][0]["source"] = "s1"
        self.assertFalse(parsed("B", role, job, status, json.dumps(data))["verified"])
        key = "example/result[0]"
        schema = schema_for("applications", premise_quote=True, targets={key: "Result."}, packet=self.packet,
                            reference_37d9bf9=True)
        proof = schema["properties"]["results"]["properties"][key]
        self.assertEqual(proof["properties"]["contrast"], {"type": "string"})
        self.assertIn("contrast", proof["required"])
        self.assertNotIn("determinant", proof["properties"])
