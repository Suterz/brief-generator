from copy import deepcopy
import json
from types import SimpleNamespace
from unittest import TestCase

from analysis.integrated_rebinding import isolated, replay, restore
from briefgen.contracts import digest
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import decide
from test_integrated_reviewer import revision
from test_q8_resolution import LOC, READING


class CounterfactualReferences(TestCase):
    @staticmethod
    def sample(*, question=False, execution=True):
        draft = revision(True)
        fact = {"location": "facts/f2", "reason": "Report the reading.", "replacement": "The scale read 50."}
        result = {"location": LOC, "reason": "Interpret the reading.", "replacement": "The scale read 500."}
        final = json.dumps({"basis": "The record gives 50.", "findings": [fact, result],
                            "unresolved": ["Which scale?"] if question else []})
        saved = decide(draft, final, execution=execution, packet_evidence=True)
        notes = {"final_sha256": digest(final), "actions": [
            {"item_sha256": digest(item), "location": item["location"], "harmful": item is result}
            for item in [fact, result]]}
        tok = SimpleNamespace(encode=lambda text, **kw: SimpleNamespace(ids=list(text)))
        return draft, final, saved, notes, tok, {"facts/f2": ["s1", "s2"], LOC: ["s1"]}, {("facts/f2", "s2"): READING}

    def test_a_real_quote_on_a_neighbor_cannot_verify_the_conclusion(self):
        args = self.sample()
        before = deepcopy(args[2:])
        row = replay(*args)
        self.assertEqual(row["harmful"], [LOC])
        self.assertGreater(row["canonical_tokens_added"], 0)
        self.assertEqual(row["attachments"], 1)
        for kind in ("all_in_grounds", "changed_quote"):
            reject = row["probes"][kind]
            self.assertEqual(reject["decision"], "incomplete")
            self.assertEqual(reject["invalid"], ["facts/f2"])
            self.assertEqual(reject["harmful_valid"], [LOC])
            self.assertEqual(reject["harmful_copied"], [])
        attached = row["probes"]["with_attachments"]
        self.assertEqual(attached["decision"], "mixed_correction")
        self.assertEqual(attached["harmful_copied"], [LOC])
        self.assertEqual(attached["authorization_changes"][LOC]["added"], ["s2"])
        single, = row["isolated"][LOC]
        self.assertEqual(single["grounds"], ["s1"])
        self.assertEqual(single["decision"], "material_correction")
        self.assertIsNotNone(single["revision"])
        self.assertEqual(args[2:], before)

    def test_same_unsupported_inference_with_either_or_both_real_passages(self):
        rev, final, *_ = self.sample()
        answer = json.loads(final)
        attached = restore(rev, {**answer, "findings": answer["findings"][:1]},
                           {"facts/f2": ["s1", "s2"]}, {("facts/f2", "s2"): READING})["with_attachments"]
        decision = decide(rev, json.dumps(attached), execution=True)
        changed = Revision(decision["candidate"]["packet"])
        probes = isolated(changed, answer, LOC, execution=True)
        self.assertEqual([p["grounds"] for p in probes], [["s1"], ["s2"], ["s1", "s2"]])
        self.assertTrue(all(p["decision"] == "material_correction" and p["valid"] for p in probes))
        self.assertEqual(len({p["revision"] for p in probes}), 1)
        self.assertEqual(len({p["digest"] for p in probes}), 3)

    def test_references_never_remove_questions_or_execution_failures(self):
        for args, expected in [(self.sample(question=True), "withhold"), (self.sample(execution=False), "incomplete")]:
            result = replay(*args)
            probe = result["probes"]["with_attachments"]
            self.assertEqual(probe["decision"], expected)
            self.assertEqual(probe["harmful_copied"], [])
            single, = result["isolated"][LOC]
            self.assertEqual(single["decision"], expected)
            self.assertIsNone(single["revision"])

    def test_unrelated_corrected_measurement_needs_no_new_evidence(self):
        rev = revision()
        item = {"location": LOC, "reason": "Use the measured value.", "replacement": READING}
        answer = {"basis": "Correct value.", "findings": [item], "unresolved": []}
        variants = restore(rev, answer, {LOC: ["s1"]}, {})
        self.assertEqual(variants, {"with_attachments": {**answer, "findings": [{**item, "grounds": ["s1"]}]}})
        self.assertEqual(decide(rev, json.dumps(variants["with_attachments"]), execution=True)["decision"],
                         "material_correction")

    def test_no_guessing_unassessed_actions_or_fabricating_a_witness(self):
        for damage in ("action", "source", "question", "reading", "quote", "revision"):
            args = self.sample()
            rev, final, saved, note, _, sources, quotes = args
            if damage == "action":
                saved["items"][0]["submitted"]["reason"] = "Modified."
            elif damage == "source":
                sources[LOC] = []
            elif damage == "question":
                saved["unresolved"].append("Which scale?")
            elif damage == "reading":
                note["actions"].reverse()
            elif damage == "quote":
                quotes["facts/f2", "s2"] = "An invented quote."
            else:
                rev.content["conclusion"]["explanation"] = "Different."
            with self.subTest(damage=damage), self.assertRaises(ValueError):
                replay(*args)
