from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.research_benchmark import make_bundle
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_q8_inputs import check_packet
from scripts.research_q8_json_repair import REPAIR_SCHEMA
from scripts.research_q8_plain import claims
from scripts.research_q8_resolution import citation_copy, resolve


LOC = "conclusion[0]"
READING = "The final reading was 50."
COMPLETE = {"status": "complete", "scorable": True}


def fixture(citation=False):
    data = ("scale", "citation" if citation else "fact", "Which reading was recorded?",
            "The scale was checked." if citation else READING, READING,
            READING if citation else "The final reading was 25.", "Independent key.")
    with TemporaryDirectory() as tmp:
        packet = whole_packet(make_bundle(Path(tmp) / "demo", data, False))
    tasks = {role: {"findings": [], "verified": True} for role in ("recorded_facts", "explanations", "bindings")}
    if citation:
        tasks["bindings"]["findings"] = [
            {"kind": "citation_repair", "source": "s2", "location": loc,
             "reason": "Only the second record supplies the reading.", "witness_offsets": [0, len(READING)]}
            for loc in ("facts/f2", LOC)]
    else:
        tasks["explanations"]["findings"] = [
            {"kind": "material_correction", "source": "s1", "location": LOC, "reason": "Inconsistent number.",
             "replacement": READING}]
    return messages_for(packet)[1], tasks


class ResolutionTests(TestCase):
    def test_unmatched_observation_and_failed_execution_never_reach_writer(self):
        user, tasks = fixture()
        no_calls = lambda *_: self.fail("unverified repair")
        tasks["bindings"]["verified"] = False
        self.assertEqual(resolve(user, tasks, "A", no_calls, write_single=True)["disposition"], "incomplete")
        tasks["bindings"]["verified"] = True
        tasks["recorded_facts"]["binding_observations"] = [{"location": LOC, "source": "s1"}]
        self.assertEqual(resolve(user, tasks, "A", no_calls, write_single=True)["disposition"], "withhold")
        del tasks["bindings"]
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            resolve(user, tasks, "A", no_calls, write_single=True)

    def test_identical_drafts_preserve_both_owners_and_sole_text_without_automatic_credit(self):
        user, tasks = fixture()
        proposal = tasks["explanations"]["findings"][0]
        proposal["replacement"] = "Specify that 50 was recorded."
        tasks["recorded_facts"]["findings"] = [{**proposal, "witness_offsets": [0, len(READING)]}]

        def submit(stage, messages, schema):
            self.assertEqual(stage, "objection")
            self.assertIsNone(schema)
            self.assertEqual(messages[1], user)
            return COMPLETE, "KEEP|candidate-1|Wrong number.\nKEEP|candidate-2|Wrong observation."

        outcome = resolve(user, tasks, "A", submit, write_single=False)
        options = outcome["targets"][LOC]["replacement_options"]
        self.assertEqual(options, [{"text": proposal["replacement"], "roles": ["explanations", "recorded_facts"]}])
        self.assertEqual(outcome["edits"][LOC], {"binding_additions": [], "method": "sole",
                                                "replacement": proposal["replacement"]})

    def test_adjudication_retains_initial_findings_and_only_sends_kept_target(self):
        user, tasks = fixture()
        proposal = tasks["explanations"]["findings"][0]
        tasks["recorded_facts"]["findings"] = [
            {**proposal, "replacement": "The scale indicated 50.", "witness_offsets": [0, len(READING)]},
            {**proposal, "location": "facts/f1", "reason": "Optional rewrite.", "witness_offsets": [0, len(READING)]}]
        original = deepcopy(tasks)
        calls = []

        def submit(stage, messages, schema):
            self.assertEqual(messages[1], user)
            self.assertNotIn("Independent key.", str(messages))
            calls.append(stage)
            if stage == "objection":
                self.assertEqual(len(schema["properties"]), 3)
                return COMPLETE, json.dumps({f"candidate-{i}": {"action": "KEEP" if i < 3 else "DISMISS",
                                                                "reason": "Verified in the supplied record."}
                                             for i in (1, 2, 3)})
            self.assertEqual(schema, REPAIR_SCHEMA)
            self.assertTrue(messages[2]["content"].startswith("Edit target conclusion[0]\nOriginal: "))
            self.assertNotIn("Optional rewrite.", messages[2]["content"])
            return COMPLETE, json.dumps({"action": "edit", "replacement": READING, "justification": "Use s1."})

        result = resolve(user, tasks, "B", submit, write_single=False)
        self.assertEqual(calls, ["objection", "repair-01"])
        self.assertEqual(tasks, original)
        self.assertEqual(result["initial"]["tasks"], original)
        self.assertEqual(list(result["edits"]), [LOC])
        self.assertEqual(result["edits"][LOC]["replacement"], READING)
        self.assertEqual(result["checked"]["tasks"]["recorded_facts"]["findings"],
                         original["recorded_facts"]["findings"][:1])

    def test_writer_withhold_and_invalid_replacement_remain_distinct(self):
        user, tasks = fixture()
        draft = tasks["explanations"]["findings"][0]
        draft["replacement_options"] = [draft.pop("replacement")]
        for state, text in (("incomplete", '{"action":"edit","replacement":"facts/f1","justification":"Source."}'),
                            ("withhold", '{"action":"withhold","justification":"The records conflict."}')):
            result = resolve(user, tasks, "C", lambda *_: (COMPLETE, text), write_single=True)
            self.assertEqual(result["disposition"], state)
            self.assertNotIn("replacement", result["edits"][LOC])
            self.assertEqual(result["checked"]["disposition"], "material_correction")

    def test_typed_binding_cannot_erase_a_material_objection_without_independent_support(self):
        user, tasks = fixture(citation=True)
        tasks["recorded_facts"]["findings"] = [
            {"kind": "material_correction", "location": LOC, "source": "s1", "reason": "Missing support.",
             "replacement": "Another sentence.", "witness_offsets": [0, len("The scale was checked.")]}]
        check = lambda *_: (COMPLETE, "BIND_ONLY|candidate-1|s2|Record 2 covers this claim.")
        self.assertEqual(resolve(user, tasks, "A", check, write_single=False)["disposition"], "citation_repair")
        tasks["bindings"]["findings"].pop()
        self.assertEqual(resolve(user, tasks, "A", check, write_single=False)["disposition"], "withhold")

    def test_citation_copy_is_additive_and_does_not_invent_a_finding_for_a_dependent_location(self):
        user, tasks = fixture(citation=True)
        source = check_packet(user)
        no_calls = lambda *_: self.fail("citation went to writer")
        result = resolve(user, tasks, "A", no_calls, write_single=True)
        revised = check_packet(citation_copy(user, result))
        self.assertEqual(source, check_packet(user))
        self.assertEqual(claims(source), claims(revised))
        self.assertEqual(revised["retained_excerpts"], source["retained_excerpts"])
        self.assertEqual(set(result["edits"]), {LOC, "facts/f2"})
        for loc in result["edits"]:
            self.assertEqual(source["citation_map"][loc]["direct"], ["s1"])
            self.assertEqual(revised["citation_map"][loc]["direct"], ["s1", "s2"])
        tasks["bindings"]["findings"].pop()
        partial = resolve(user, tasks, "A", no_calls, write_single=False)
        self.assertEqual(list(partial["edits"]), ["facts/f2"])
        self.assertEqual(check_packet(citation_copy(user, partial)), revised)
        for change in ({"binding_additions": ["s1"]}, {"replacement": READING}, {"binding_additions": ["s7"]}):
            altered = deepcopy(result)
            altered["edits"][LOC].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                citation_copy(user, altered)
        tasks["bindings"]["findings"][0]["witness_offsets"] = [0, 200]
        bad = resolve(user, tasks, "A", no_calls, write_single=False)
        self.assertEqual(bad["disposition"], "incomplete")
        self.assertIn("witness", bad["validation_error"])
