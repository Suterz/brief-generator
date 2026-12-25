"""Descriptive populations and grades from a fictional scale task only."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from analysis.diagnostic_grades import assemble, identity
from analysis.diagnostic_outcomes import (
    binding_choices, contrasts, describe, distinct_first, repeat_set, responsibilities, select_originals,
)
from briefgen.contracts import digest
from scripts.research_q8_direct import schema_for
from scripts.research_q8_resolution import resolve
from test_diagnostic_grades import example
from test_q8_resolution import LOC


def scored(**options):
    study, users, key, notes = example(**options)
    calls = study["records"]["sample"]["calls"]
    for role, answer in calls.items():
        answer.update(raw_id=role, request_sha256=digest(role), model_sha256="frozen", rendered_sha256=digest(role),
                      token_ids_sha256=digest(role), final_sha256=digest(answer["final"]), reasoning_sha256="opaque")
    study["order"] = list(calls)
    if options.get("clear"):
        notes["sample"]["roles"]["recorded_facts"].update(science="incorrect", evidence=False)
        notes["sample"]["educational"] = False
    counts = (0, 0, 1, 3) if options.get("citation") else (0, 1, 0, 3)
    with patch.dict("scripts.research_q8_scoring.COUNTS", {"sample": counts}):
        grades, scores = assemble(study, users, key, notes)
    return study, users, key, grades, scores


def binding_request(data, row):
    user = data[1]["sample"]
    schema = schema_for(json.loads(user["content"]), "bindings")
    request = {"messages": [{}, user], "response_format": {"json_schema": {"schema": schema}}}
    row["roles"]["bindings"]["request_sha256"] = digest(request)
    return {row["block"]: {"sample.bindings": request}}


class OutcomesTests(TestCase):
    def test_no_submitted_answer_fails_strict_without_inventing_a_scientific_or_recording_error(self):
        study, users, key, notes = example(clear=True)
        record, note = study["records"]["sample"], notes["sample"]
        key["sample"]["expected"] = "accept"
        study["config"]["key_sha256"] = digest(key)
        study["order"] = list(record["calls"])
        for role, call in record["calls"].items():
            call["request_sha256"] = digest(role)
        record["calls"]["recorded_facts"].update(execution=False, contract=None, final=None, response_sha256=None)
        tasks = record["result"]["initial"]["tasks"]
        tasks["recorded_facts"] = {"status": "interrupted", "verified": False, "findings": []}
        record["result"] = resolve(users["sample"], tasks, study["config"]["arm"], self.fail, write_single=False)
        note["roles"]["recorded_facts"].update(science="incomplete", submitted="incomplete", premises=False,
                                             evidence=False, faithful=False, basis="No response.")
        note["primary_sha256"] = identity(digest(users["sample"]), tasks, record["calls"])
        with patch.dict("scripts.research_q8_scoring.COUNTS", {"sample": (1, 0, 0, 3)}):
            data = assemble(study, users, key, notes)
        summary = describe("historical", (study, users, key, *data))["summary"]
        self.assertEqual(summary["science"], {"incomplete": 1, "correct": 2})
        self.assertEqual(summary["issues"], {"incomplete": 1, "execution_failure": 1})
        self.assertEqual(summary["axes"]["faithful"], 0)
        self.assertEqual(summary["strict"], 0)

    def test_separate_binding_choices_from_role_correctness_and_material_overlap(self):
        for options, owners, writers, usable in [
                ({"competing": True}, ["explanations", "recorded_facts"], 1, 1),
                ({"bad_quote": True}, ["recorded_facts"], 0, 0), ({"clear": True}, [], 0, 0)]:
            data = scored(**options)
            rows = describe("matched", data)["originals"]
            report = responsibilities(rows, binding_request(data, rows[0]))
            self.assertEqual(report["possible_attachments"], {"matched/sample": 0})
            self.assertEqual(report["bindings"]["none"]["submitted"], {"clear": 1})
            self.assertEqual(report["material"], [{"submitters": owners, "locations": 1,
                                                   "verified_sufficient": usable, "writer": writers, "usable": usable}])
        data = scored(citation=True, conflict=True)
        row, = describe("matched", data)["originals"]
        requests = binding_request(data, row)
        result = responsibilities([row], requests)
        self.assertEqual(result["possible_attachments"], {"matched/sample": 5})
        self.assertEqual(result["bindings"]["required"]["science"], {"correct": 1})
        self.assertEqual(result["material"], [])
        self.assertFalse(row["strict"])
        request = requests["matched"]["sample.bindings"]
        request["response_format"]["json_schema"]["schema"]["properties"]["findings"]["maxItems"] = 0
        with self.assertRaisesRegex(ValueError, "request or packet"):
            binding_choices(row, request)
        row["roles"]["bindings"]["request_sha256"] = digest(request)
        with self.assertRaisesRegex(ValueError, "schema disagrees"):
            binding_choices(row, request)

    def test_proposals_writers_citations_and_exclusions_have_separate_counts(self):
        panel = describe("matched", scored(competing=True))
        totals = panel["summary"]
        self.assertEqual((totals["primary"], totals["writers"], totals["strict"]), (3, 1, 1))
        self.assertEqual(totals["submitted"]["text"]["n"], 2)
        self.assertEqual(totals["edits"]["writer"]["n"], 1)
        self.assertTrue(panel["originals"][0]["required"][LOC]["usable"])
        self.assertEqual(totals["issues"], {})
        totals = describe("matched", scored(citation=True))["summary"]
        self.assertEqual(totals["edits"]["attachment"]["n"], 2)
        self.assertEqual(totals["by_expected"]["citation_repair"]["explicit"], 2)
        self.assertEqual(totals["by_expected"]["citation_repair"]["sufficient_lost"], 0)
        bad = describe("matched", scored(bad_quote=True))["summary"]
        self.assertEqual(bad["submitted"]["text"]["excluded"], 1)
        self.assertEqual(bad["by_expected"]["material_correction"]["explicit"], 0)
        self.assertIn("structural_failure", bad["issues"])
        self.assertNotIn("execution_failure", bad["issues"])
        miss = describe("matched", scored(clear=True))["summary"]
        self.assertEqual(miss["science"], {"incorrect": 1, "correct": 2})
        self.assertIn("false_material_acceptance", miss["issues"])
        self.assertNotIn("recording_failure", miss["issues"])
        self.assertEqual(miss["axes"]["faithful"], 1)

    def test_valid_binding_proposals_blocked_by_another_role_remain_visible(self):
        totals = describe("matched", scored(citation=True, conflict=True))["summary"]
        changes = totals["by_expected"]["citation_repair"]
        self.assertEqual([changes[k] for k in ("locations", "submitted", "verified_sufficient",
                                             "explicit", "usable", "sufficient_lost")], [2, 2, 2, 0, 0, 2])
        self.assertEqual(totals["decisions"], {"incomplete": 1})
        self.assertEqual(totals["submitted"]["citation"]["excluded"], 2)
        self.assertEqual(totals["submitted"]["text"]["unnecessary"], 1)
        self.assertIn("structural_failure", totals["issues"])
        self.assertFalse(totals["strict"])

    def test_first_attempt_grouping_cannot_favor_a_passing_repeat(self):
        first = {"expected": "accept", "case_id": "one", "strict": False, "brief_sha256": "a", "question": "Q"}
        second = {**first, "case_id": "two", "strict": True, "brief_sha256": "b", "expected": "material_correction"}
        repeat = {**first, "case_id": "three", "strict": True}
        single = {**first, "case_id": "four", "question": "R", "brief_sha256": "c"}
        initial, repeats, pairs, singles = distinct_first([first, second, repeat, single])
        self.assertEqual(initial, [first, second, single])
        self.assertEqual(singles, [single])
        self.assertEqual(repeats, [["one", "three"]])
        self.assertFalse(pairs[0]["both"])
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            distinct_first([first, second, {**repeat, "expected": "citation_repair"}])

    def test_same_request_changed_decision_and_completion_reuse(self):
        before = select_originals(scored())
        after = select_originals(scored(clear=True))
        with self.assertRaisesRegex(ValueError, "reused"):
            repeat_set("repeat", before, after, same_request=True)
        for call in after[0]["sample"]["calls"].values():
            call["raw_id"] += "-second"
        results = repeat_set("repeat", before, after, same_request=True)
        self.assertEqual((results["same_science"], results["same_final"], results["same_targets"]), (2, 2, 2))
        self.assertFalse(results["same_disposition"] or results["same_strict"])
        with self.assertRaisesRegex(ValueError, "unmatched"):
            repeat_set("seed", before, after, same_request=False)
        for call in after[0]["sample"]["calls"].values():
            call["request_sha256"] += "-seed"
        self.assertEqual(repeat_set("seed", before, after, same_request=False)["calls"], 3)

    def test_excluded_finding_and_clearance_differ_even_with_identical_operational_targets(self):
        before = select_originals(scored(bad_quote=True))
        after = select_originals(scored(clear=True))
        for call in after[0]["sample"]["calls"].values():
            call["raw_id"] += "-second"
        result = repeat_set("repeat", before, after, same_request=True)
        self.assertEqual((result["same_targets"], result["same_submitted_locations"],
                          result["same_submitted_targets"]), (3, 2, 2))
        answer = after[0]["sample"]["calls"]["recorded_facts"]
        value = json.loads(before[0]["sample"]["calls"]["recorded_facts"]["final"])
        value["findings"][0]["source"] = "changed"
        answer["final"] = json.dumps(value)
        result = repeat_set("repeat", before, after, same_request=True)
        self.assertEqual((result["same_submitted_locations"], result["same_submitted_targets"]), (3, 2))

    def test_matched_contrasts_preserve_subject_and_seed(self):
        rows = []
        for block in ("premises-437", "premises-1437"):
            for v in ("implicit", "explicit", "fixed", "conditional"):
                passed = v != "implicit" or block == "premises-437"
                rows.append({"block": block, "subject": "scale", "variant": v, "case_id": block + "/" + v,
                             "roles": {"applications": {"science": "correct" if passed else "incorrect",
                                                         "submitted": "clear"}},
                             "matched": passed, "strict": passed and v != "conditional", "actual": "accept",
                             "unnecessary": False, "repair_ok": passed, "proposals": []})
        result = contrasts(rows)
        self.assertEqual(result["passed"]["implicit_explicit_science"], {"explicit": 1, "both": 1})
        self.assertEqual(result["passed"]["fixed_conditional_science"], {"both": 2})
        self.assertEqual(result["passed"]["fixed_conditional_strict"], {"fixed": 2})
        with self.assertRaisesRegex(ValueError, "missing variant"):
            contrasts(rows[:-1])
        with self.assertRaisesRegex(ValueError, "invalid"):
            contrasts(rows + [deepcopy(rows[0])])
