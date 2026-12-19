import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scripts.diagnose_reasoning import schema_response_format
from scripts.research_holistic import preflight
from scripts.research_q8_json_repair import REPAIR_SCHEMA, parse_replacement
from scripts.research_q8_json_roles import parse_role, schema_for


class Q8JsonRepairTests(TestCase):
    def test_json_edit_uses_request_identity_without_model_echo(self):
        status = {"scorable": True, "status": "complete"}
        answer = {"action": "edit", "replacement": "The record does not establish the counts.",
                  "justification": "Neither bag size was recorded."}
        result = parse_replacement(json.dumps(answer), status, "case-1", "conclusion[0]")
        self.assertEqual(result["proposals"], {"case-1": {"location": "conclusion[0]",
                         "replacement": answer["replacement"], "reason": answer["justification"]}})
        self.assertFalse(parse_replacement(json.dumps(answer), {**status, "scorable": False},
                                           "case-1", "conclusion[0]")["verified"])

    def test_application_repair_uses_only_a_graded_target_and_the_original_brief(self):
        from pathlib import Path

        from scripts.research_q8_json_repair import prepare_application_repairs

        label = "fresh.dev-07.applications"
        loc = "example/result[0]"
        prior = Path("/example/observations")
        packet = {"role": "user", "content": '{"complete_brief":{"example":{"result":"The result."}}}'}
        records = {label: {"runtime_verified": True, "response_contract": "pass", "findings": [
            {"kind": "material_correction", "location": loc, "reason": "The comparison lacks a premise."},
        ]}}
        grades = {label: {"passed": True, "basis": "A valid counterexample defeats the result.",
                          "response_sha256": "captured-response", "repair_targets": [loc]}}
        with patch("scripts.research_q8_json_repair.read", side_effect=[
            records, {"request": {"messages": [{"role": "system"}, packet]}},
        ]), patch("scripts.research_q8_json_repair.sha", return_value="captured-response"), patch(
            "scripts.research_q8_json_repair.exact_claims", return_value={loc: "The result."}
        ):
            job, = prepare_application_repairs(prior, grades).values()
            self.assertEqual(job["input"][1], packet)
            self.assertEqual(job["target"], loc)
        with patch("scripts.research_q8_json_repair.read", return_value=records), patch(
            "scripts.research_q8_json_repair.sha", return_value="another-response"
        ), self.assertRaisesRegex(ValueError, "independently graded"):
            prepare_application_repairs(prior, grades)

    def test_shape_does_not_displace_semantic_contract(self):
        status = {"scorable": True, "status": "complete"}
        for invalid in (
            '{"action":"edit","justification":"Something changed."}',
            '{"action":"edit","replacement":"conclusion[9]","justification":"The target."}',
            '{"action":"edit","replacement":"A sentence.","justification":" "}',
            '{"action":"edit","replacement":"A sentence.","justification":"Reason","target":"conclusion[9]"}',
            '{"action":"withhold","replacement":"A sentence.","justification":"Unresolved."}',
            '{"action":"withhold","action":"edit","replacement":"A sentence.","justification":"Reason"}',
        ):
            with self.subTest(invalid=invalid):
                self.assertFalse(parse_replacement(invalid, status, "case", "conclusion[0]")["verified"])
        valid = parse_replacement('{"action":"withhold","justification":"The source is unavailable."}',
                                  status, "case", "conclusion[0]")
        self.assertEqual(valid["proposals"]["case"]["withhold"], "The source is unavailable.")

    def test_preflight_uses_schema_bearing_render_and_checks_native_prefix(self):
        call = SimpleNamespace(endpoint="http://local")
        messages = [{"role": "system", "content": "review instruction"},
                    {"role": "user", "content": "the complete case"}]
        fmt = schema_response_format(REPAIR_SCHEMA)
        rendered = "Reasoning Effort: 50 (range 1-100)\nreview instruction\nschema\nthe complete case<think>"
        with patch("scripts.research_holistic.api", side_effect=[{"prompt": rendered}, {"tokens": list(range(200))}]) as api:
            ready = preflight(call, "deepseek-q8", messages, 24576, completion_limit=13800,
                              reasoning_effort="low", response_format=fmt)
        self.assertEqual(api.call_args_list[0].args[2], {"messages": messages, "response_format": fmt})
        self.assertEqual(api.call_args_list[1].args[2]["content"], rendered)
        self.assertEqual(ready["reserved_headroom"], 24576 - 13800 - 200)

    def test_json_citation_requires_exact_unbound_evidence_and_witness(self):
        status = {"scorable": True, "status": "complete"}
        packet = {"citation_map": {"facts/f1": {"direct": ["s1"]}, "conclusion[0]": {"direct": ["s1"]}},
                  "retained_excerpts": [{"id": "s1", "quote": "The records are organized by date."},
                                       {"id": "s2", "quote": "The recorded date is 1912."}]}
        answer = {"checks": [{"location": loc, "sources": ["s1"], "basis": "Check the stated date scope."}
                             for loc in packet["citation_map"]],
                  "summary": "The year needs its retained original entry.",
                  "findings": [{"location": "facts/f1", "source": "s2", "source_quote": "The recorded date is 1912.",
                                "reason": "The unbound excerpt supplies the year."}]}
        good = parse_role(json.dumps(answer), status, packet, "bindings")
        self.assertEqual(good["findings"][0]["source"], "s2")
        for field, wrong in (("source", "s1"), ("source_quote", "The recorded date is 1921."),
                             ("location", "conclusion[9]")):
            with self.subTest(field=field):
                bad = {**answer, "findings": [{**answer["findings"][0], field: wrong}]}
                self.assertFalse(parse_role(json.dumps(bad), status, packet, "bindings")["verified"])

    def test_factual_json_summary_is_not_a_second_verdict(self):
        status = {"scorable": True, "status": "complete"}
        packet = {"citation_map": {"facts/f1": {"direct": ["s1"]}, "conclusion[0]": {"direct": ["s1"]}},
                  "retained_excerpts": [{"id": "s1", "quote": "The rule applies only to small swings."}]}
        answer = {"checks": [{"location": loc, "sources": ["s1"], "basis": "Check the small-angle scope."}
                             for loc in packet["citation_map"]],
                  "summary": "The first fact correctly limits the rule.",
                  "findings": [{"location": "conclusion[0]", "source": "s1",
                                "source_quote": "The rule applies only to small swings.",
                                "reason": "The conclusion extends the rule beyond small swings.",
                                "replacement": "For small swings, the rule gives the comparison."}],
                  "binding_observations": []}
        row = parse_role(json.dumps(answer), status, packet, "recorded_facts")
        self.assertTrue(row["verified"])
        self.assertEqual(row["findings"][0]["kind"], "material_correction")
        bad = {**answer, "unresolved": "The task cannot be resolved."}
        self.assertFalse(parse_role(json.dumps(bad), status, packet, "recorded_facts")["verified"])

    def test_dot_alias_is_exact_and_cannot_supply_an_unsupported_case_premise(self):
        from scripts.research_q8_json_roles import canonical_location, result_proofs

        packet = {"citation_map": {"example/result[0]": {}, "example/assumptions[0]": {}},
                  "complete_brief": {
                      "introduction": {"explanation": "Compare the displays.", "fact_ids": []},
                      "conclusion": {"explanation": "The taller display is predicted.", "fact_ids": []},
                      "example": {"scenario": "Two displays are used.", "assumptions": "Both use equal units.",
                                  "result": "The larger number represents a greater height.", "limits": "No data were measured."},
                  }}
        loc = "example.result[0]"
        self.assertEqual(canonical_location(loc, packet), "example/result[0]")
        self.assertEqual(canonical_location("example.result", packet), "example.result")
        item = {"location": loc, "target": packet["complete_brief"]["example"]["result"],
                "premise": "Same displayed scale.", "case_quote": "Both use equal units.", "supported": True}
        self.assertEqual(set(result_proofs([item], packet, premise_quote=True)), {"example/result[0]"})
        with self.assertRaisesRegex(ValueError, "literal case input"):
            result_proofs([{**item, "case_quote": item["target"]}], packet, premise_quote=True)
        with self.assertRaisesRegex(ValueError, "blank evidence"):
            result_proofs([{**item, "supported": False}], packet, premise_quote=True)
        assumptions = "Both use equal units. Both baselines are zero."
        packet["complete_brief"]["example"]["assumptions"] = assumptions
        result_proofs([{**item, "case_quote": assumptions}], packet, premise_quote=True)
        unsupported = {**item, "supported": False, "case_quote": ""}
        check = {"location": "example/result[0]", "contrast": "The baselines could differ."}
        proofs = result_proofs([unsupported], packet, premise_quote=True, checks=[check])
        self.assertEqual(proofs["example/result[0]"]["contrast"], check["contrast"])
        with self.assertRaisesRegex(ValueError, "blank evidence"):
            result_proofs([unsupported], packet, premise_quote=True,
                          checks=[{**check, "location": "example/assumptions[0]"}])

    def test_keyed_results_require_every_target_without_reproducing_target_text(self):
        from scripts.research_q8_json_repair import decode

        targets = {"example/result[0]": "One result.", "example/result[1]": "Another result."}
        schema = schema_for("applications", premise_quote=True, targets=targets)["properties"]["results"]
        evidence = {"case_quote": "", "supported": False, "contrast": "That input could differ."}
        payload = {key: evidence for key in targets}
        self.assertEqual(decode(json.dumps(payload), schema), payload)
        with self.assertRaises(ValueError):
            decode(json.dumps({"example/result[0]": evidence}), schema)
        with self.assertRaises(ValueError):
            decode(json.dumps({**payload, "transfer/answer[0]": evidence}), schema)

    def test_integrated_binding_distinguishes_empty_disposition_from_unbound_evidence(self):
        status = {"scorable": True, "status": "complete"}
        packet = {"citation_map": {"facts/f1": {"direct": ["s1"]}, "conclusion[0]": {"direct": ["s1"]}},
                  "retained_excerpts": [{"id": "s1", "quote": "The comparison applies to small swings."}]}
        answer = {"checks": [{"location": loc, "sources": ["s1"], "basis": "Scope is small swings."}
                             for loc in packet["citation_map"]],
                  "summary": "The source is already attached.", "findings": [], "unresolved": []}
        self.assertTrue(parse_role(json.dumps(answer), status, packet, "bindings", integrated=True)["verified"])
        proposal = {"location": "conclusion[0]", "source": "s1",
                    "source_quote": packet["retained_excerpts"][0]["quote"], "reason": "Adds the scope."}
        for bad in ({**answer, "unresolved": "None."}, {**answer, "findings": [proposal]}):
            self.assertFalse(parse_role(json.dumps(bad), status, packet, "bindings", integrated=True)["verified"])
        packet["retained_excerpts"].append({"id": "s2", "quote": "Lengths are measured in meters."})
        addition = {**proposal, "source": "s2", "source_quote": "Lengths are measured in meters."}
        proposed = {**answer, "findings": [addition]}
        self.assertTrue(parse_role(json.dumps(proposed), status, packet, "bindings", integrated=True)["verified"])

        from scripts.research_q8_json_repair import decode
        packet["citation_map"]["facts/f1"]["direct"] = ["s2"]
        shape = schema_for("bindings", packet=packet)["properties"]["findings"]
        self.assertEqual(decode(json.dumps([addition]), shape), [addition])
        with self.assertRaises(ValueError):
            decode(json.dumps([{**addition, "location": "facts/f1"}]), shape)

    def test_integrated_worked_proof_requires_a_determinant_and_a_contrast(self):
        from scripts.research_q8_json_repair import decode

        target = {"example/result[0]": "One result."}
        packet = {"retained_excerpts": [], "citation_map": {key: {} for key in target}}
        schema = schema_for("applications", premise_quote=True, targets=target, packet=packet)
        proof_schema = schema["properties"]["results"]["properties"]["example/result[0]"]
        proof = {"supported": True, "determinant": "Scale", "case_quote": "Same scale.",
                 "contrast": "Changing either scale would break the stated equal-scale condition."}
        self.assertEqual(decode(json.dumps(proof), proof_schema), proof)
        for key in ("determinant", "contrast"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                decode(json.dumps({**proof, key: ""}), proof_schema)

    def test_schema_adjudication_never_creates_an_unmatched_binding(self):
        from scripts.research_passage_objections import apply_decisions
        from scripts.research_q8_json_gate import parse_adjudication

        item = {"kind": "material_correction", "location": "conclusion[0]"}
        inventory = {"candidate-1": ("facts", 0, item)}
        raw = '{"action":"BIND_ONLY","source":"s2","reason":"Accurate claim, citation gap."}'
        checked = parse_adjudication(raw, inventory)
        result = {"tasks": {"facts": {"verified": True, "findings": [item]}}}
        verifier = {"findings": []}
        apply_decisions(result, inventory, checked, verifier)
        self.assertEqual(result["tasks"]["facts"]["findings"], [item])
        self.assertEqual(verifier["findings"][0]["kind"], "withhold")

    def test_checked_rival_survives_support_and_preserves_unresolved_locations(self):
        from scripts.research_q8_application_decisions import application_findings

        cases = {"example/result[0]": "The second signal is audibly brighter.",
                 "transfer/answer[0]": "The listener can identify the instrument."}
        evidence = {
            "example/result[0]": {"support": "established", "rival": "changes_result",
                                  "basis": "Weak nonzero upper partials need not change the perceived brightness."},
            "transfer/answer[0]": {"support": "unresolved", "rival": "none",
                                   "basis": "The applicable waveform is not specified."},
        }
        findings = application_findings(cases, evidence)
        self.assertEqual([(row["location"], row["kind"]) for row in findings],
                         [("example/result[0]", "material_correction"), ("transfer/answer[0]", "withhold")])
        with self.assertRaisesRegex(ValueError, "coverage"):
            application_findings(cases, {"example/result[0]": evidence["example/result[0]"]})

    def test_excluded_rival_is_neither_a_defect_nor_positive_support(self):
        from scripts.research_q8_application_decisions import application_findings

        loc = "example/result[0]"
        cases = {loc: "At the same sunlight angle, height is proportional to shadow length."}
        evaluation = {"support": "established", "rival": "excluded",
                      "basis": "Different angles violate the explicit antecedent."}
        self.assertEqual(application_findings(cases, {loc: evaluation}), [])
        self.assertEqual(application_findings(cases, {loc: {**evaluation, "support": "none"}})[0]["kind"],
                         "withhold")

    def test_ordered_request_distinguishes_same_schema_with_different_field_order(self):
        from scripts.diagnose_reasoning import ordered_request

        first = {"properties": {"evidence": {"type": "string"}, "finding": {"type": "string"}}}
        last = {"properties": dict(reversed(tuple(first["properties"].items())))}
        self.assertEqual(first, last)
        self.assertNotEqual(ordered_request(first), ordered_request(last))
        self.assertEqual(list(json.loads(ordered_request(first))["properties"]), ["evidence", "finding"])

    def test_application_evidence_derives_a_finding_from_witnesses_without_approval(self):
        from scripts.research_q8_application_decisions import parse_application_evidence

        loc = "example/result[0]"
        sentence = "If both use equal units, a larger number represents a greater height."
        rule = {"source": "s1", "quote": "With equal units, compare the numbers."}
        packet = {
            "complete_brief": {"introduction": {"explanation": "Compare displays.", "fact_ids": []},
                               "conclusion": {"explanation": "Check the units.", "fact_ids": []},
                               "example": {"scenario": "Two displays are used.", "assumptions": "One scale is unknown.",
                                           "result": sentence, "limits": "No data were measured."}},
            "citation_map": {loc: {"direct": ["s1"]}},
            "retained_excerpts": [{"id": "s1", "quote": rule["quote"]},
                                  {"id": "unbound", "quote": rule["quote"]}],
        }
        support = {"inputs": [{"scope": "antecedent", "quote": "If both use equal units"}],
                   "rule": rule, "basis": "The result follows within its explicit equal-units antecedent."}
        candidate = {"change": "Use different units per display.", "effect": "The comparison can reverse.",
                     "rule": rule}
        row = {"location": loc, "support": [support], "rivals": [candidate], "unresolved": []}
        parse = lambda row: parse_application_evidence(json.dumps({"results": [row]}), packet)
        self.assertEqual(parse(row)["findings"][0]["kind"], "material_correction")
        excluded = {**candidate, "excluded_by": support["inputs"][0]}
        self.assertEqual(parse({**row, "rivals": [excluded]})["findings"], [])
        with self.assertRaisesRegex(ValueError, "authorized evidence"):
            parse({**row, "rivals": [{**candidate, "rule": {**rule, "source": "unbound"}}]})
        with self.assertRaisesRegex(ValueError, "exact case input"):
            parse({**row, "rivals": [{**excluded, "excluded_by": {"scope": "antecedent", "quote": sentence}}]})
        with self.assertRaisesRegex(ValueError, "exact case input"):
            parse({**row, "rivals": [{**excluded, "excluded_by": {"scope": "example_setup", "quote": "On another site"}}]})
        setup = packet["complete_brief"]["example"]
        setup["assumptions"] = "One scale is unknown. The displays use the same unit."
        scope = {"scope": "example_setup", "quote": setup["assumptions"]}
        proof = {**support, "inputs": [scope]}
        validated = parse({**row, "support": [proof], "rivals": []})
        self.assertEqual(validated["case_witnesses"][loc]["inputs"][0],
                         {"field": "example/assumptions", "offsets": (0, len(setup["assumptions"]))})
        setup["limits"] = setup["assumptions"]
        with self.assertRaisesRegex(ValueError, "exact case input"):
            parse({**row, "support": [proof], "rivals": []})
