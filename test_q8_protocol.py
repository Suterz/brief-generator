import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, read, save
from scripts.research_benchmark import make_bundle
from scripts.research_holistic import messages_for, whole_packet
from scripts.research_q8_inputs import instructions
from scripts.research_q8_plain_screen import collect_inventory, publish
from scripts.research_q8_protocol import STAGES, Transactions, isolated_bundle, review, workflow
from scripts.research_q8_resolution import citation_copy
from test_q8_resolution import COMPLETE, LOC, READING, fixture


CHECKS = "CHECK|facts/f1|s1|First record.|Scope.\nCHECK|conclusion[0]|-|Reading.|Comparison.\n"
CLEAR = CHECKS + "CLEAR|No change needed."


class WorkflowTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "panel"
        self.folder.mkdir()

    def test_stages_have_two_independent_controls_and_no_other_suites(self):
        self.assertEqual(tuple(STAGES), ("first", "repeat", "matched", "development", "historical", "core"))
        self.assertEqual(STAGES["first"], ("controls", 437, False))
        self.assertEqual(STAGES["repeat"], ("controls", 1437, True))
        self.assertEqual(STAGES["core"], ("core", 1437, True))

    def test_missing_role_execution_cannot_be_replaced_by_an_adjudicator(self):
        users = {"private": fixture()[0]}
        jobs, roles = instructions("A", users)
        order = []

        def invoke(label, messages, schema):
            order.append(label)
            if label.endswith("recorded_facts"):
                return {"status": "runtime_error", "scorable": False}, ""
            return COMPLETE, CLEAR

        result = review(users, jobs, roles, "A", False, SimpleNamespace(invoke=invoke))
        self.assertEqual(order, list(jobs))
        self.assertEqual(result["private"]["disposition"], "incomplete")
        self.assertEqual(result["private"]["edits"], {})

    def test_full_fresh_citation_rereview_uses_the_derived_packet_exactly_once(self):
        data = ("scale", "citation", "Which reading was recorded?", "The scale was checked.", READING, READING,
                "Private basis.")
        bundle = make_bundle(self.root / "sample", data, False)
        original = messages_for(whole_packet(bundle))[1]
        users = {"hidden": original}
        jobs, roles = instructions("A", users)
        study = {"arm": "A", "roles": roles, "write_single": False, "citation_rereview": True}
        calls = []

        def invoke(label, messages, schema):
            calls.append((label, messages[1]))
            self.assertNotIn("hidden", str(messages))
            if label == "hidden.bindings":
                return COMPLETE, CHECKS + "\n".join(f"CITATION|{loc}|s2|{READING}|Only s2 gives the number."
                                                    for loc in ("facts/f2", LOC))
            return COMPLETE, CLEAR

        def copy(root, case, ref, user, revised):
            return isolated_bundle(bundle, user, revised, ref["bundle_sha256"])

        t = SimpleNamespace(invoke=invoke, bundle=copy)
        result = workflow(study, users, {"hidden": {"bundle_sha256": digest(bundle)}}, jobs, t)["hidden"]
        self.assertEqual(result["disposition"], "citation_repair")
        amended = citation_copy(original, result)
        self.assertEqual(result["rereview"]["disposition"], "accept")
        self.assertEqual(calls, [(key, original) for key in jobs] + [("citation-" + key, amended) for key in jobs])
        self.assertEqual(result["bundle"]["evidence"], bundle["evidence"])
        self.assertEqual(original, messages_for(whole_packet(bundle))[1])
        with self.assertRaisesRegex(ValueError, "source bundle"):
            isolated_bundle(bundle, original, amended, "other")

    def test_c_seals_raw_finals_before_indexing_with_no_grade_or_packet_leak(self):
        user, _ = fixture()
        users = {"hidden": user}
        jobs, roles = instructions("C", users)
        events = []
        content = " \nI find no issue in my scope.\n"

        def seal(science, prefix):
            self.assertEqual(list(science), list(jobs))
            self.assertTrue(all(job["seed"] == 1437 for job in science.values()))
            events.append("sealed")

        def invoke(label, messages, schema, *, extraction=False):
            events.append(label)
            if not extraction:
                self.assertEqual(messages[1], user)
                return COMPLETE, content
            self.assertEqual(events, [*jobs, "sealed", "hidden.extract"])
            self.assertNotIn("complete_brief", str(messages))
            self.assertNotIn("hidden", str(messages))
            rows = json.loads(messages[1]["content"])
            for row in rows:
                self.assertEqual("".join(row["passages"].values()), content)
            text = json.dumps({"observations": [{"kind": "clear", "passages": list(row["passages"])} for row in rows]})
            save(self.folder / f"{label}.response.json", {"final": text})
            return COMPLETE, text

        t = SimpleNamespace(invoke=invoke, seal=seal, seed=1437, folder=self.folder)
        results = review(users, jobs, roles, "C", False, t)
        outcome = results["hidden"]
        self.assertEqual(outcome["extraction"]["candidate"]["disposition"], "accept")
        self.assertEqual(outcome["disposition"], "incomplete")
        self.assertTrue(all("two distinct" in task["protocol_error"] for task in outcome["initial"]["tasks"].values()))
        self.assertFalse(outcome["edits"])
        self.assertEqual(events, [*jobs, "sealed", "hidden.extract"])

    def test_no_generation_reuse_or_extraction_seed_drift(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            Transactions(self.folder, 437)
        calls = Transactions(self.folder, 1437, call=object())
        with patch("scripts.research_q8_protocol.capture",
                   return_value={"status": "preflight_failure", "scorable": False}) as send:
            calls.invoke("science", [])
            self.assertEqual(send.call_args.kwargs["seed"], 1437)
            calls.invoke("index", [], {"type": "object"}, extraction=True)
            self.assertEqual(send.call_args.kwargs["seed"], 437)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                calls.invoke("science", [])
            self.assertEqual(send.call_count, 2)

    def test_citation_inventory_cannot_replace_first_inventory(self):
        for prefix in ("", "citation-"):
            seal = {"records": {}, "round": prefix}
            receipt = {"science_sha256": digest(seal), "grader": "reader", "reviews": {}}

            def submit(inputs, *_):
                publish(self.folder, receipt, prefix=prefix)
                return inputs, [], []

            with patch("scripts.research_q8_plain_screen.select.select", side_effect=submit):
                self.assertEqual(collect_inventory(self.folder, seal, prefix=prefix), digest(receipt))
        self.assertEqual(read(self.folder / "science.json")["round"], "")
        self.assertEqual(read(self.folder / "citation-science.json")["round"], "citation-")
