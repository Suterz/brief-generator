from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from briefgen.reviewer_scoped import (
    LAW, NUMERIC, ORDER, _normalize_audit, _scope, alternatives, arithmetic_expression,
    brief_graph, dependencies, explicit_fixed, formal_call,
    integrity_check, row_contract,
)
from briefgen.reviewer_v8 import review_bundle
from briefgen.runtime import ModelOutputLimit
from test_reviewer_v8 import review_fixture


class ScopedReviewerTests(unittest.TestCase):
    def test_verified_calculation_is_available_only_with_authorized_operands(self):
        brief, pack, request, _, _ = review_fixture()
        pack["passages"].append({"id": "d2", "quote": "An unrelated observation."})
        brief["content"]["derivations"] = [
            {"id": "calc-1", "expression": "3 * 8", "result": "24", "operands": ["d1"]},
            {"id": "calc-2", "expression": "4 * 8", "result": "32", "operands": ["d2"]},
        ]
        brief["content"]["conclusion"]["explanation"] = "The result is 24."

        class Call:
            identity = {"model": "test"}

            def __call__(self, name, skill, packet, schema, tokens):
                assessments = {}
                for item in packet["items"]:
                    ref = "d1"
                    if item["id"].startswith("conclusion["):
                        self_test.assertIn("calc-1", item["allowed"])
                        self_test.assertNotIn("calc-2", item["allowed"])
                        ref = "calc-1"
                    assessments[item["id"]] = {"status": "supported", "evidence_ids": [ref],
                                               "gap_ids": [], "challenge": "none", "reason": "Test."}
                return assessments

        self_test = self
        with TemporaryDirectory() as folder:
            receipt = review_bundle(Path(folder), Call(), request, {}, pack, brief, "test", profile="scoped")
        self.assertEqual(receipt["decision"], "accept")
        witness = next(row for row in receipt["resolved_witnesses"] if row["span"] == "calc-1")
        self.assertEqual(witness["role"], "verified_calculation")
        self.assertEqual(witness["evidence_ids"], ["d1"])

    def test_normal_entry_point_resolves_ids_and_withholds_uncertainty(self):
        brief, pack, request, _, _ = review_fixture()

        class Call:
            identity = {"model": "test"}

            def __call__(self, name, skill, packet, schema, tokens):
                return {row["id"]: {
                    "status": "uncertain" if row["id"].startswith("conclusion[") else "supported",
                    "evidence_ids": ["d1"], "gap_ids": [], "challenge": "none", "reason": "Test.",
                } for row in packet["items"]}

        with TemporaryDirectory() as folder:
            result = review_bundle(Path(folder), Call(), request, {}, pack, brief, "test", profile="scoped")
        self.assertEqual(result["decision"], "withhold")
        self.assertEqual(result["uncertain"], ["conclusion[0]"])
        self.assertEqual(result["resolved_witnesses"][0]["quote"], pack["passages"][0]["quote"])
        self.assertFalse(result["findings"])

    def test_failed_formalization_requires_separate_affirmative_support(self):
        for claim, status, decision in (
            ("Total freight charge follows from pallet count and the fee per pallet.", "supported", "accept"),
            ("Pallet count alone fixes the total freight charge.", "requires_premise", "reject"),
            ("This shipment will incur the depot surcharge.", "uncertain", "withhold"),
        ):
            with self.subTest(status=status), TemporaryDirectory() as folder:
                brief, pack, request, _, _ = review_fixture()
                brief["content"]["conclusion"]["explanation"] = claim
                pack["passages"][0]["quote"] = (
                    "Total freight charge equals pallet count times the fee per pallet. "
                    "A depot surcharge can apply under conditions not specified here.")

                class Call:
                    identity = {"model": "test"}

                    def __call__(self, name, skill, packet, schema, tokens):
                        if name.endswith("-law"):
                            return {"law": None}
                        if name.endswith("-dependency-check"):
                            return {"status": status, "evidence_ids": ["d1"],
                                    "reason": "Compare the stated inputs with the source rule."}
                        return {row["id"]: {
                            "status": "supported", "evidence_ids": ["d1"], "gap_ids": [],
                            "challenge": "dependency" if row["text"] == claim else "none",
                            "reason": "Initial assessment.",
                        } for row in packet["items"]}

                receipt = review_bundle(Path(folder), Call(), request, {}, pack, brief, "test",
                                        profile="scoped")
                self.assertEqual(receipt["decision"], decision)
                self.assertEqual([entry["status"] for entry in receipt["challenges"]],
                                 ["not_formalized", f"dependency_{status}"])

    def test_gap_is_actionable_without_authorizing_uncited_support(self):
        item = {"allowed": ["s1"]}
        texts = {"s1": "Eligible.", "s2": "Uncited."}
        assessment = {"status": "requires_premise", "evidence_ids": ["s1"], "gap_ids": ["s2"]}
        self.assertIsNone(row_contract(item, assessment, texts))
        assessment.update(status="supported", evidence_ids=["s2"], gap_ids=[])
        self.assertIn("authorized", row_contract(item, assessment, texts))

    def test_scope_limit_does_not_require_a_source_asserting_its_absence(self):
        item = {"allowed": ["s1"]}
        assessment = {"status": "source_limit", "evidence_ids": [], "gap_ids": [], "challenge": "none"}
        self.assertIsNone(row_contract(item, assessment, {"s1": "A record."}))
        assessment["challenge"] = "dependency"
        self.assertIn("cannot carry", row_contract(item, assessment, {"s1": "A record."}))

    def test_prose_in_arithmetic_slot_earns_one_targeted_retry(self):
        calls = []
        law = {"expression": "x * y", "source_id": "s1",
               "variables": [{"name": "x", "meaning": "rate"}, {"name": "y", "meaning": "time"}]}

        def call(name, skill, packet, schema, tokens):
            calls.append(name)
            if name.endswith("-contract"):
                self.assertIn("Only computable arithmetic", packet["contract_correction"]["error"])
                return {"law": {**law, "assumptions": []}}
            return {"law": {**law, "assumptions": [{"left": "x", "operator": "=", "right": "an hourly rate"}]}}

        self.assertEqual(formal_call(call, "law", None, {}, "law", LAW, "expression")["assumptions"], [])
        self.assertEqual(calls, ["law", "law-contract"])

    def test_focused_checks_trigger_on_counts_and_sequences_not_incidental_words(self):
        self.assertTrue(NUMERIC.search("The seal succeeded in 444 of 495 trials."))
        self.assertTrue(NUMERIC.search("About 90% of the trials succeeded."))
        self.assertFalse(NUMERIC.search("Blindfolded seals followed the trail."))
        self.assertTrue(ORDER.search("The keyblock is printed first and then each colour block."))
        self.assertFalse(ORDER.search("A seal can follow a fish after the fish is out of sight."))
        self.assertFalse(ORDER.search("The method then computes each quota."))
        self.assertFalse(ORDER.search("The sample is diluted in order to measure it."))

    def test_only_scalar_arithmetic_over_declared_variables_is_formal(self):
        self.assertTrue(arithmetic_expression("5.24 + 1.44*Mw", {"Mw"}))
        self.assertTrue(arithmetic_expression("897934 / 41", set()))
        self.assertFalse(arithmetic_expression("897,934 / 41", set()))
        self.assertFalse(arithmetic_expression("P % 4", {"P"}))
        self.assertFalse(arithmetic_expression("log(E) * 1.5", {"E"}))
        self.assertFalse(arithmetic_expression("x * rate", {"x"}))

    def test_unanchored_scope_with_a_conflicting_case_is_uncertain(self):
        def call(name, skill, packet, schema, tokens):
            if name == "case-alternative":
                return {"alternative": {"changed_variable": "relative amplitude",
                                        "changed_input": "weak harmonics",
                                        "matching_case": "A.",
                                        "case": "The tone sounds dull."}}
            if name == "case-effect":
                return {"rule": "obeys", "reason": "The rule is unchanged."}
            if name in {"case-case-scope", "case-case-scope-contract"}:
                return {"scope": "outside", "basis": "unstated", "anchors": [],
                        "reason": "The amplitude is unspecified."}
            if name == "case-outcome":
                return {"outcome": "conflicts", "reason": "Dull versus bright."}
            raise AssertionError(name)

        status, detail = alternatives(call, "case", lambda name: name,
                                      {"text": "The harmonic-rich tone sounds brighter."}, {}, {})
        self.assertEqual(status, "uncertain")
        self.assertEqual(detail["case_scope"]["scope"], "uncertain")

    def test_unauthorized_law_source_is_not_formalized_not_a_reviewer_error(self):
        def call(name, skill, packet, schema, tokens):
            return {"law": {"expression": "x * 2", "source_id": "s9",
                            "variables": [{"name": "x", "meaning": "input"}], "assumptions": []}}

        verdict, detail = dependencies(call, "test", lambda name: name,
                                       {"text": "The output doubles the input."}, {"s1": "Output is twice input."}, {})
        self.assertEqual(verdict, "not_formalized")
        self.assertEqual(detail["invalid_source_id"], "s9")

    def test_focused_check_retries_an_unauthorized_citation(self):
        calls = []

        def call(name, skill, packet, schema, tokens):
            calls.append(name)
            if name.endswith("-contract"):
                return {"status": "supported", "evidence_ids": ["d1"], "reason": "Retried."}
            return {"status": "supported", "evidence_ids": ["d2"], "reason": "Wrong span."}

        item = {"text": "One seal succeeded in 444 of 495 trials.", "allowed": ["d1"]}
        result = integrity_check(call, "test", lambda name: name, "attribution", item, {"d1": "One seal."})
        self.assertEqual(result["evidence_ids"], ["d1"])
        self.assertEqual(calls, ["test-attribution", "test-attribution-contract"])

    def test_unformalizable_law_returns_none_instead_of_raising(self):
        calls = []

        def call(name, skill, packet, schema, tokens):
            calls.append(name)
            return {"law": {"expression": "P % 4 = 0", "source_id": "s1",
                            "variables": [{"name": "P", "meaning": "position"}], "assumptions": []}}

        self.assertIsNone(formal_call(call, "law", None, {}, "law", LAW, "expression"))
        self.assertEqual(calls, ["law", "law-contract"])

    def test_fixed_input_requires_a_real_case_witness(self):
        variables = [{"name": "t", "meaning": "duration"}]
        fixed = [{"variable": "t", "quote": "equal durations"}]
        self.assertEqual(explicit_fixed(fixed, "At equal durations, compare volumes.", {}, variables), ["t"])
        with self.assertRaisesRegex(ValueError, "exact quotation"):
            explicit_fixed(fixed, "The rate determines the total volume.", {}, variables)

    def test_output_limit_retry_does_not_supply_the_matching_case_as_evidence(self):
        checks = []

        def call(name, skill, packet, schema, tokens):
            checks.append((name, tokens))
            if name == "case-alternative":
                raise ModelOutputLimit("truncated")
            if name == "case-alternative-budget":
                return {"alternative": {"changed_variable": "duration",
                                        "changed_input": "duration",
                                        "matching_case": "An extra assumption.",
                                        "case": "A different duration gives another result."}}
            self.assertNotIn("matching_case", packet)
            if name == "case-admission":
                return {"status": "admitted", "reason": "Duration is not fixed."}
            if name == "case-case-scope":
                self.assertNotIn("evidence", packet)
                return {"scope": "within", "reason": "Same mechanism and scope."}
            if name == "case-outcome":
                self.assertEqual(set(packet), {"target", "hypothetical_result"})
                return {"outcome": "conflicts", "reason": "Different total."}
            self.assertNotIn("target", packet)
            return {"rule": "obeys", "reason": "Same governing law."}

        verdict, _ = alternatives(call, "case", lambda name: name, {"text": "The totals match."}, {}, {})
        self.assertEqual(verdict, "counterexample")
        self.assertGreater(checks[1][1], checks[0][1])

    def test_free_or_unstated_scope_cannot_be_declared_outside(self):
        row = {"text": "The two tones are equally loud and the second contains harmonics."}
        changed = {"changed_variable": "relative harmonic amplitudes",
                   "changed_input": "relative harmonic amplitudes",
                   "case": "The harmonics are extremely weak."}
        outputs = [
            {"scope": "outside", "basis": "free", "anchors": [],
             "reason": "The setup leaves the relative amplitudes free."},
            {"scope": "outside", "basis": "unstated", "anchors": [],
             "reason": "The target does not specify the relative amplitudes."},
        ]
        for output in outputs:
            with self.subTest(output=output["basis"]):
                result = _scope(lambda *args, **kwargs: output, "case", lambda name: name,
                                row, changed, {})
                self.assertNotEqual(result["scope"], "outside")

    def test_outside_scope_requires_a_fixed_input_anchor(self):
        row = {"text": "At a fixed 3 s duration, the volume is compared."}
        changed = {"changed_variable": "duration",
                   "changed_input": "duration is changed to 4 s",
                   "case": "The duration is 4 s."}
        output = {"scope": "outside", "basis": "fixed",
                  "anchors": [{"variable": "duration", "quote": "fixed 3 s duration"}],
                  "reason": "The target fixes the duration."}
        result = _scope(lambda *args, **kwargs: output, "case", lambda name: name,
                        row, changed, {})
        self.assertEqual(result["scope"], "outside")
        self.assertEqual(result["anchors"], output["anchors"])

    def test_unsupported_source_limit_fact_is_not_a_reviewer_error(self):
        brief, pack, request, _, _ = review_fixture()

        class Call:
            identity = {"model": "test"}

            def __call__(self, name, skill, packet, schema, tokens):
                if name.startswith("scoped-test-introduction"):
                    self_test.assertIn("verified-f1", packet["items"][0]["allowed"])
                return {row["id"]: {
                    "status": "source_limit" if row["id"].startswith("facts/") else "supported",
                    "evidence_ids": [] if row["id"].startswith("facts/") else ["d1"],
                    "gap_ids": [], "challenge": "none", "reason": "A textual boundary.",
                } for row in packet["items"]}

        self_test = self
        with TemporaryDirectory() as folder:
            result = review_bundle(Path(folder), Call(), request, {}, pack, brief, "test", profile="scoped")
        self.assertEqual(result["decision"], "accept")

    def test_verified_fact_from_another_section_is_not_available(self):
        brief, pack, request, _, _ = review_fixture()
        pack["passages"].append({"id": "d2", "quote": "A separate observation."})
        brief["content"]["facts"].append(
            {"id": "f2", "proposition": "A separate observation.", "scope": "",
             "evidence_ids": ["d2"], "requirements": []})
        brief["content"]["conclusion"]["fact_ids"] = ["f2"]

        class Call:
            identity = {"model": "test"}

            def __call__(self, name, skill, packet, schema, tokens):
                for row in packet["items"]:
                    if row["id"].startswith("conclusion[") or row["id"].startswith("introduction["):
                        self_test.assertNotIn("verified-f2" if row["id"].startswith("introduction[")
                                              else "verified-f1", row["allowed"])
                def reference(row):
                    if row["id"].startswith("facts/f2") or row["id"].startswith("conclusion["):
                        return "d2"
                    return "d1"
                return {row["id"]: {
                    "status": "supported", "evidence_ids": [reference(row)],
                    "gap_ids": [], "challenge": "none", "reason": "Test.",
                } for row in packet["items"]}

        self_test = self
        with TemporaryDirectory() as folder:
            review_bundle(Path(folder), Call(), request, {}, pack, brief, "test", profile="scoped")

    def test_audit_group_sends_the_skill_path_to_the_runtime(self):
        from briefgen.reviewer_scoped import audit_group

        class Call:
            def __call__(self, name, skill, packet, schema, tokens):
                self.skill = skill
                return {row["id"]: {"status": "non_claim", "evidence_ids": [],
                                    "gap_ids": [], "challenge": "none", "reason": "Test."}
                        for row in packet["items"]}

        call = Call()
        rows = [{"id": "intro[0]", "text": "A sentence.", "allowed": ["d1"]}]
        audit_group(call, "test-audit", lambda name: Path(f"scoped-{name}.md"),
                    rows, {"d1": "A sentence."}, {})
        self.assertEqual(call.skill, Path("scoped-audit.md"))

    def test_supported_verdict_with_an_uncited_gap_becomes_a_missing_premise(self):
        result = {"steps/1[1]": {"status": "supported", "evidence_ids": ["d1"],
                                 "gap_ids": ["d2"], "challenge": "none", "reason": "Needs d2."}}
        adjusted = _normalize_audit(result, [{"id": "steps/1[1]"}])
        self.assertEqual(adjusted["steps/1[1]"]["status"], "requires_premise")
        self.assertIn("contract_adjustment", adjusted["steps/1[1]"])

    def test_outline_cycle_is_rejected(self):
        brief, _, _, _, _ = review_fixture()
        brief["content"]["steps"] = [
            {"id": "step-1", "explanation": "A.", "fact_ids": ["f1"], "requires": ["step-2"]},
            {"id": "step-2", "explanation": "B.", "fact_ids": ["f1"], "requires": ["step-1"]},
        ]
        brief["content"]["conclusion"]["requires"] = ["step-1", "step-2"]
        with self.assertRaisesRegex(ValueError, "not earlier|circular"):
            brief_graph(brief)

    def test_faithful_mapping_can_transcribe_a_wrong_claim(self):
        outputs = {
            "test-law": {"law": {"expression": "rate * time", "source_id": "s1",
                                 "variables": [{"name": "rate"}, {"name": "time"}], "assumptions": []}},
            "test-explicit-fixed": {"fixed": []},
            "test-predictor": {"predictor": {"predictor": "rate", "relation": "determined_by", "assumptions": []}},
            "test-source-fidelity": {"status": "faithful", "reason": "Source equals the product."},
            "test-target-fidelity": {"status": "faithful", "reason": "The claim omits time."},
            "test-mapping": {"status": "admissible", "reason": "The assignments are in scope."},
        }

        def call(name, skill, packet, schema, tokens):
            if name == "test-source-fidelity":
                self.assertEqual(set(packet), {"law", "evidence", "target", "setup",
                                               "verified_intermediates"})
            if name == "test-target-fidelity":
                self.assertNotIn("law", packet)
                self.assertNotIn("evidence", packet)
            return outputs[name]

        verdict, trace = dependencies(call, "test", lambda name: name, {"text": "Rate determines the total."},
                                      {"s1": "Total equals rate times time."}, {})
        self.assertEqual(verdict, "counterexample")
        self.assertNotEqual(*trace["witness"]["source_values"])
