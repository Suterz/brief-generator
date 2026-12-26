from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis.integrated_layout import recover
from briefgen.contracts import digest
from briefgen.review_revision import Revision, inventory, origins_for
from briefgen.reviewer_integrated import COMPARISONS, SUMMARY, decide, evidence_witness, messages, schema_for
from scripts import research_q8_integrated as experiment
from scripts.research_q8_integrated import PANELS, boundary
from test_q8_resolution import LOC, READING, fixture


def revision(citation=False):
    return Revision(json.loads(fixture(citation)[0]["content"]), legacy=True)


def rebuild(packet):
    _, mapping, _, checked = inventory(packet["complete_brief"], origins_for(packet), {})
    return Revision({**packet, "citation_map": mapping, "checked_calculations": checked})


def action(location=LOC, **fields):
    return {"location": location, "reason": "The record gives the measurement.", "grounds": [], **fields}


def attach(location):
    return action(location, add_evidence=[{"source": "s2", "quote": READING}])


def review(rev, *items, unresolved=None, execution=True):
    final = {"basis": "The record gives 50.", "findings": list(items), "unresolved": unresolved or []}
    return decide(rev, json.dumps(final), execution=execution)


class IntegratedTests(TestCase):
    def test_whole_input_and_addresses(self):
        v = revision()
        system, user = messages(v)
        self.assertEqual(system["role"], "system")
        request = json.loads(user["content"])
        for k in v.packet.keys() - {"citation_map"}:
            self.assertEqual(request[k], v.packet[k])
        self.assertEqual(set(request["citation_map"]), v.targets.keys())
        values = schema_for(v)["properties"]["findings"]["items"]["properties"]
        self.assertEqual(values["location"]["enum"], list(v.targets))
        self.assertIn("scopes/f1", v.targets)
        for k, target in v.targets.items():
            row = request["citation_map"][k]
            self.assertEqual(v.authorized(k), {w for name, ids in row.items() if name != "starts" for w in ids})
        self.assertEqual(review(v)["decision"], "accept")

    def test_material_edit_and_stale_revision(self):
        v = revision()
        edit = action(replacement=READING, grounds=["s1"])
        report = review(v, edit)
        self.assertEqual(report["decision"], "material_correction")
        copy = Revision(report["candidate"]["packet"])
        self.assertEqual(copy.targets[LOC].value, READING)
        self.assertNotEqual(v.targets[LOC].value, READING)
        self.assertEqual(v.revision, digest(v.packet))
        with self.assertRaisesRegex(ValueError, "stale"):
            copy.apply(v.revision, [edit])
        v.content["facts"][0]["scope"] = "different"
        with self.assertRaisesRegex(ValueError, "stale"):
            v.apply(v.revision, [edit])

    def test_reading_order_keeps_the_exact_lesson_and_all_dependencies(self):
        p = revision(True).packet
        b = p["complete_brief"]
        b["steps"][0].update(explanation="The scale was checked.\n  Its reading was recorded.", requires=["f1"])
        step = b["steps"][0]["id"]
        b["terms"] = [{"term": "reading", "definition": "a value", "fact_ids": ["f1"], "first_step": step}]
        b["example"] = {"origin": ["s1"], "steps": [step], "scenario": "Measure.", "assumptions": "A scale.",
                        "result": READING, "limits": "Just this reading."}
        b["transfer"] = {"question": "What did it show?", "answer": "50.", "reasoning": READING, "fact_ids": ["f2"]}
        b["derivations"] = [{"id": "c", "expression": "25*2", "result": "50", "operands": ["s1"]}]
        v = rebuild(p)
        for comparisons in (False, True):
            policy, before = messages(v, comparisons=comparisons)
            after, user = messages(v, comparisons=comparisons, lesson_first=True)
            self.assertEqual(after, policy)
            data = json.loads(user["content"])
            lesson = data["complete_brief"]
            self.assertEqual(list(lesson)[:3], ["introduction", "steps", "conclusion"])
            self.assertEqual(lesson["steps"], [{"explanation": b["steps"][0]["explanation"]}])
            self.assertEqual(list(lesson["example"]), ["scenario", "assumptions", "result", "limits"])
            self.assertEqual(list(lesson["transfer"]), ["question", "answer", "reasoning"])
            self.assertEqual(data["authoring_record"]["declared_links"]["steps/0"]["requires"], ["f1"])
            self.assertEqual(data["authoring_record"]["assignment"], p["assignment"])
            self.assertEqual(data["citation_map"], json.loads(before["content"])["citation_map"])
            restored = recover(user)
            self.assertEqual((restored.packet, restored.targets, restored.revision), (v.packet, v.targets, v.revision))

    def test_reading_order_audit_rejects_missing_links_and_wrong_addresses(self):
        v = revision(True)
        user = messages(v, lesson_first=True)[1]
        for damage in ("missing", "conflict", "extra", "start", "binding"):
            data = json.loads(user["content"])
            links = data["authoring_record"]["declared_links"]
            if damage == "missing":
                del links["introduction"]
            elif damage == "conflict":
                links["introduction"]["explanation"] = "Changed."
            elif damage == "extra":
                links["facts/f3"] = links["facts/f2"]
            elif damage == "start":
                data["citation_map"][LOC]["starts"] = "Wrong sentence."
            else:
                data["citation_map"][LOC]["direct"].append("s2")
            with self.subTest(damage=damage), self.assertRaises(ValueError):
                recover({**user, "content": json.dumps(data)})

    def test_comparison_changes_only_the_basis(self):
        self.assertEqual(PANELS["science-relations"], PANELS["science"])
        v = revision(True)
        pair = messages(v, comparisons=True)
        pair[0]["content"] = pair[0]["content"].replace(COMPARISONS, SUMMARY)
        self.assertEqual(pair, messages(v))
        shape = deepcopy(schema_for(v, comparisons=True))
        shape["properties"]["basis"] = schema_for(v)["properties"]["basis"]
        self.assertEqual(shape, schema_for(v))
        items = [attach("facts/f2"), attach(LOC)]
        row = {"asserted": "The recorded reading is 50.", "established": "Only s2 gives the reading.",
               "impact": "The teacher needs that passage at both assertions."}
        answer = {"basis": [row], "findings": items, "unresolved": []}
        final = json.dumps(answer)
        paired = decide(v, final, execution=True, comparisons=True)
        self.assertEqual(paired["basis"], [row])
        self.assertEqual(paired["candidate"], review(v, *items)["candidate"])
        self.assertEqual(paired["decision"], "citation_repair")
        self.assertEqual(decide(v, final, execution=True)["decision"], "incomplete")
        for basis in ([], "Supported.", [{**row, "asserted": "  "}], [{"asserted": "Only one field"}]):
            invalid = decide(v, json.dumps({**answer, "basis": basis}), execution=True, comparisons=True)
            self.assertEqual(invalid["decision"], "incomplete")
            self.assertEqual([r["submitted"] for r in invalid["items"]], items)
            self.assertNotIn("candidate", invalid)

    def test_native_citation_propagation_and_frozen_text(self):
        v = revision(True)
        report = review(v, attach("facts/f2"), attach(LOC))
        self.assertEqual(report["decision"], "citation_repair")
        copy = Revision(report["candidate"]["packet"])
        self.assertEqual(set(report["candidate"]["authorization_changes"]), {"facts/f2", LOC, "scopes/f2"})
        self.assertEqual(copy.local, {})
        self.assertEqual(v.targets, copy.targets)
        self.assertEqual(copy.content["facts"][1]["evidence_ids"], ["s1", "s2"])
        self.assertFalse(review(copy, attach(LOC))["items"][0]["valid"])

    def test_mixed_action_and_unauthorized_grounds(self):
        v = revision(True)
        item = {**attach(LOC), "replacement": "The final scale reading was 50."}
        r = review(v, item)
        self.assertEqual(r["decision"], "mixed_correction")
        copy = Revision(r["candidate"]["packet"])
        self.assertEqual(copy.authorized(LOC), {"s1", "s2"})
        self.assertEqual(copy.authorized("facts/f2"), {"s1"})
        self.assertEqual(copy.targets[LOC].value, item["replacement"])
        self.assertTrue(review(v, {**item, "grounds": ["s2"]})["errors"])

    def test_invalid_neighbors_preserve_valid_item_without_partial_application(self):
        v = revision(True)
        for bad in (action(), action(replacement=READING), action(replacement="Replace the wording."),
                    action(replacement=LOC), action(grounds=["s2"], replacement="Changed."),
                    action(add_evidence=[{"source": "s2", "quote": "missing"}]),
                    action(replacement="A" * 3001), {}, None):
            r = review(v, attach("facts/f2"), bad)
            self.assertEqual(r["decision"], "incomplete")
            self.assertEqual([row["valid"] for row in r["items"]], [True, False])
            self.assertNotIn("candidate", r)
        self.assertTrue(all(not i["valid"] for i in review(v, attach(LOC), attach(LOC))["items"]))

    def test_readable_actions_survive_an_invalid_envelope(self):
        v = revision(True)
        items = [attach(LOC), action("facts/f2")]
        valid = {"basis": "A source is missing.", "findings": items, "unresolved": []}
        for metadata in ({"basis": None}, {"basis": ""}, {"unresolved": None}, {"extra": 0}):
            r = decide(v, json.dumps({**valid, **metadata}), execution=True)
            self.assertEqual(r["decision"], "incomplete")
            self.assertEqual([item["submitted"] for item in r["items"]], items)
            self.assertEqual([item["valid"] for item in r["items"]], [True, False])
            self.assertNotIn("candidate", r)

    def test_undefined_arithmetic_fails_only_the_item_and_blocks_the_copy(self):
        p = revision(True).packet
        p["complete_brief"]["derivations"] = [{"id": "c", "expression": "7*6", "result": "42", "operands": ["s1"]}]
        v = rebuild(p)
        for expression, value in (("1/0", "50"), ("0^-1", "50"), ("25*2", "1/0"),
                                  ("10^2+1", "≈1000"), ("10^1.44*2", "≈758.6")):
            edit = action("derivations/c", calculation={"expression": expression, "result": value, "operands": ["s1"]})
            r = review(v, attach("facts/f2"), edit, attach(LOC))
            self.assertEqual(r["decision"], "incomplete")
            self.assertEqual([row["valid"] for row in r["items"]], [True, False, True])
            self.assertEqual(r["items"][1]["submitted"], edit)
            self.assertNotIn("candidate", r)

    def test_local_citation_cannot_be_copied_to_two_assertions(self):
        v = revision(True)
        r = review(v, {**attach(LOC), "replacement": "The reading was 50. The scale was calibrated."})
        self.assertEqual(r["decision"], "incomplete")
        self.assertIn("ambiguous local citation", r["errors"][0])
        self.assertNotIn("candidate", r)

    def test_incomplete_execution_and_withholding(self):
        v = revision()
        self.assertEqual(review(v, execution=False)["decision"], "incomplete")
        self.assertEqual(review(v, unresolved=["Which instrument?"])["decision"], "withhold")
        for raw in ('{"basis":"A","basis":"B","findings":[],"unresolved":[]}', "", "null", '{"basis":NaN}'):
            self.assertEqual(decide(v, raw, execution=True)["decision"], "incomplete")
        with self.assertRaises(ValueError):
            evidence_witness("a a", "a")
        self.assertEqual(evidence_witness("word stands.", "“word”")["end"], 4)

    def test_repeated_text_reindexes_local_evidence_when_a_sentence_splits(self):
        packet = revision(True).packet
        packet["complete_brief"]["conclusion"]["explanation"] = f"{READING} {READING}"
        v = rebuild(packet)
        v2 = Revision(review(v, attach("conclusion[1]"))["candidate"]["packet"])
        result = review(v2, action(replacement="A scale was used. Its reading was 50."))
        v3 = Revision(result["candidate"]["packet"])
        self.assertEqual(set(v3.local), {"conclusion[2]"})
        self.assertEqual(v3.targets["conclusion[2]"].value, READING)
        self.assertNotIn("s2", v3.authorized("conclusion[1]"))
        self.assertTrue(review(v2, action(replacement="An incomplete phrase"))["errors"])
        damaged = deepcopy(v3.packet)
        damaged["local_evidence"]["conclusion[2]"]["target_sha256"] = "old"
        with self.assertRaisesRegex(ValueError, "stale"):
            Revision(damaged)

    def test_stable_fact_id_after_reordering(self):
        packet = revision(True).packet
        packet["complete_brief"]["facts"].reverse()
        v = rebuild(packet)
        copy = review(v, attach("facts/f2"))["candidate"]["packet"]["complete_brief"]
        self.assertEqual(copy["facts"][0]["id"], "f2")
        self.assertEqual(copy["facts"][0]["evidence_ids"], ["s1", "s2"])
        self.assertEqual(copy["facts"][1], v.content["facts"][1])

    def test_real_step_identity_and_fact_prerequisite(self):
        packet = revision(True).packet
        b = packet["complete_brief"]
        b["facts"][1]["evidence_ids"] = ["s2"]
        b["steps"][0].update(id="measurement", requires=["f1"], fact_ids=["f2"])
        b["conclusion"].update(requires=["measurement"])
        b["terms"] = [{"term": "reading", "definition": "value", "fact_ids": ["f2"], "first_step": "measurement"}]
        b["example"] = {"origin": ["s1"], "steps": ["measurement"], "scenario": "Measure.",
                        "result": READING, "assumptions": "A scale.", "limits": "The record."}
        v = rebuild(packet)
        self.assertEqual(v.authorized("example/result[0]"), {"s1", "s2"})
        self.assertEqual(v.authorized("terms/0"), {"s2"})
        self.assertEqual(v.packet["citation_map"]["steps/0[0]"]["via_declared_prerequisites"], ["s1"])
        copy = review(v, action("terms/0", replacement="A measured value."),
                      action("scopes/f2", replacement="This measurement."))["candidate"]
        self.assertEqual(Revision(copy["packet"]).targets["terms/0"].value, "A measured value.")

    def test_calculation_recomputed_and_semantic_relevance_left_for_review(self):
        packet = revision().packet
        b = packet["complete_brief"]
        b["derivations"] = [{"id": "c", "expression": "6*7", "result": "42", "operands": ["s1"]}]
        v = rebuild(packet)
        self.assertIn("c", v.authorized(LOC))
        self.assertNotIn("c", v.authorized("derivations/c"))
        new = {"expression": "2*25", "result": "50", "operands": ["s1"]}
        copy = review(v, action("derivations/c", calculation=new))["candidate"]
        self.assertEqual(copy["packet"]["checked_calculations"]["c"], "2*25; recomputed result: 50")
        self.assertTrue(review(v, action("derivations/c", calculation={**new, "result": "51"}))["errors"])
        self.assertTrue(review(v, action("derivations/c", replacement="Fifty."))["errors"])

    def test_caller_status_and_dependency_invalidation(self):
        for status in ("hypothetical", "approved", "lead", "uncertain"):
            p = revision().packet
            p["original_request"]["material"] = [{"id": "m", "status": status, "text": "50 kg."}]
            p["material_roles"]["m"] = status
            p["complete_brief"]["facts"][0]["evidence_ids"] = ["m"]
            if status in {"approved", "hypothetical"}:
                v = rebuild(p)
                self.assertEqual(v.authorized(LOC), {"m"})
                with self.assertRaisesRegex(ValueError, "citation map"):
                    Revision(p)
            else:
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    rebuild(p)

    def test_uncitable_material_cannot_share_a_calculation_id(self):
        p = revision().packet
        p["complete_brief"]["derivations"] = [{"id": "c", "expression": "3*2", "result": "6", "operands": ["s1"]}]
        p["original_request"]["material"] = [{"id": "c", "status": "lead", "text": "Try this reference."}]
        p["material_roles"]["c"] = "lead"
        with self.assertRaisesRegex(ValueError, "derivation IDs collide"):
            rebuild(p)

    def test_first_panel_and_server_bounds(self):
        seed, hours, cases = PANELS["science"]
        self.assertEqual((seed, hours, len(cases), len(set(cases))), (437, 10, 8, 8))
        config = {"checkpoint_calls": 18, "checkpoint_seconds": 14400}
        self.assertFalse(boundary(config, 17, 14399))
        self.assertTrue(boundary(config, 18, 1))
        self.assertTrue(boundary(config, 1, 14400))

    def test_new_checkout_cannot_repeat_the_same_ordered_requests(self):
        def inventory(version, seed):
            prompts = {k: {"request_sha256": digest([k, seed])} for k in ("first", "second")}
            return {"config": {"implementation": version, "max_calls": 2, "seed": seed},
                    "order": list(prompts), "renders": prompts}

        with TemporaryDirectory() as temp, patch.object(experiment, "launch") as launch, \
                patch.object(experiment, "execute", side_effect=RuntimeError("offline stop")) as serve:
            archive = Path(temp)

            def dispatch(version, seed):
                worker = archive / version
                worker.mkdir()
                inv = inventory(version, seed)
                launch.return_value = {"inventory": inv, "pin": digest(inv),
                                       "request_order_sha256": experiment.request_order(inv)}
                experiment.run(archive, worker, (inv, {}, set()), None, live=True)

            with self.assertRaisesRegex(RuntimeError, "offline stop"):
                dispatch("one", 437)
            record, = archive.glob("*.reserved")
            self.assertEqual(record.read_text(), "one\n")
            with self.assertRaisesRegex(ValueError, "reserved"):
                dispatch("two", 437)
            self.assertEqual(record.read_text(), "one\n")
            self.assertEqual(serve.call_count, 1)
            with self.assertRaisesRegex(RuntimeError, "offline stop"):
                dispatch("three", 1437)
            self.assertEqual(serve.call_count, 2)
