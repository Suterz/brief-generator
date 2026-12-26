from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from briefgen.contracts import (TEXT, cite_measured_values, reject_echoed_transfer, save, stated_percentages, validate,
                                verify_teaching_order)
from briefgen.runtime import generation_schema
from briefgen.workflow import Stop, bound_content_schema, candidate_passages, confirm_live, missing_decision, numbered_content


class ResearchControls(unittest.TestCase):
    def test_empty_title_selection_can_open_bounded_leads_with_evidence(self):
        from briefgen.workflow import research

        quote = "Distance traveled divided by elapsed time gives average speed."
        leads = [{"title": f"Speed {i}", "url": f"https://example.org/{i}"} for i in range(1, 5)]
        seen = []

        def broker(action, value, store):
            if action == "document":
                seen.append(value)
                return {"publisher": "Example", "page": value, "retrieved": "2026-11-30",
                        "sha256": "a" * 64, "text": quote}
            return {"pages": leads if action == "publisher-index" else []}

        def call(stage, *_):
            if stage.endswith("-select"):
                return {"open": [], "followup": []}
            return {"excerpts": [{"quote": quote, "requirements": ["speed"]}]}

        assignment = {"requirements": [{"id": "speed", "question": "What is average speed?"}],
                      "clarification": None, "searches": ["average speed", "distance and time"]}
        env = {"BRIEFGEN_OPEN_ON_EMPTY": "1", "BRIEFGEN_PASSAGE_SKILL": "v1"}
        with TemporaryDirectory() as root, patch.dict("os.environ", env), patch("briefgen.workflow.broker", broker):
            packet = research(Path(root), call, {"material": []}, assignment, 1)
        self.assertEqual(seen, [row["url"] for row in leads[:2]])
        self.assertEqual(packet["passages"][0]["quote"], quote)

    def test_speed_derivation_preserves_roles_and_exact_value(self):
        from briefgen.contracts import check_equation
        from briefgen.speed_cases import speed_derivations

        source = {"id": "trip", "status": "hypothetical",
                  "text": "In the changed case, Elm travels 8 km in 30 minutes."}
        rule = {"id": "method", "quote": "Average speed is the distance traveled divided by the time during which the motion occurs."}
        packet = {"request": {"material": [source]}, "passages": [rule]}
        derivations, examples = speed_derivations(packet)
        record, = derivations
        self.assertEqual(record["result"], "4/15")
        check_equation(record["expression"], record["result"])
        example, = examples
        self.assertEqual((example["entity"], example["speed_unit"]), ("Elm", "km/min"))
        for key in ("distance", "elapsed_time"):
            start, end = example[key]["span"]
            self.assertEqual(source["text"][start:end], example[key]["value"])
        self.assertEqual(speed_derivations({**packet, "passages": []}), ([], []))
        source["text"] = "Elm travels 8 km in 0 minutes."
        with self.assertRaisesRegex(ValueError, "zero elapsed time"):
            speed_derivations(packet)

    def test_calculates_only_explicit_same_case_pairs_with_a_retrieved_rule(self):
        from briefgen.contracts import check_equation
        from briefgen.quantity_roles import round_trip_derivations

        text = "Tank A receives 0.018 MWh and delivers 12 kWh; Tank B receives 20 kWh."
        rows = [{"id": "example", "status": "hypothetical", "text": text}]
        quote = "RTE is the ratio of net energy that is discharged to the net energy used to charge it."
        packet = {"request": {"material": rows}, "passages": [{"id": "rule", "quote": quote}]}
        derivations, examples = round_trip_derivations(packet)
        self.assertEqual(len(examples), 1)
        case, = examples
        self.assertEqual((case["entity"], case["givens"], case["method"]), ("tank a", "example", "rule"))
        for operand in (case["input"], case["return"]):
            start, stop = operand["span"]
            self.assertEqual(text[start:stop], operand["value"])
        record, = derivations
        self.assertEqual(record["result"], "200/3%")
        check_equation(record["expression"], record["result"])
        self.assertEqual(round_trip_derivations({**packet, "passages": []}), ([], []))
        rows[0] = {**rows[0], "text": "Tank A receives 0 kWh and delivers 12 kWh."}
        with self.assertRaisesRegex(ValueError, "zero input energy"):
            round_trip_derivations(packet)

    def test_contents_index_returns_openable_leaf_links_only(self):
        import json
        from briefgen.fetch import openstax_contents, textbook_leads

        tree = [{"title": "Container", "slug": "chapter", "toc_type": "chapter", "contents": [
            {"title": "<span>Speed &amp; Velocity</span>", "slug": "speed-and-velocity", "toc_type": "book-content"},
            {"title": "External host", "slug": "//example.org", "toc_type": "book-content"},
        ]}]
        state = {"content": {"book": {"tree": {"contents": tree}}}}
        body = ("<script>window.__PRELOADED_STATE__ = " + json.dumps(state) + ";</script>").encode()
        with patch("briefgen.fetch.download", return_value={"data": body, "charset": "utf-8", "requests": 1}):
            rows, receipt = openstax_contents("physics")
            self.assertEqual(rows, [("https://openstax.org/books/physics/pages/speed-and-velocity", "Speed & Velocity")])
            self.assertEqual(receipt["entries"], 1)
            self.assertEqual(len(textbook_leads("average speed", ["physics"])[0]), 1)
            self.assertFalse(textbook_leads("medieval archaeology", ["physics"])[0])
        with patch("briefgen.fetch.download", return_value={"data": b"<html>", "charset": "utf-8", "requests": 1}):
            self.assertEqual(openstax_contents("physics")[1]["error"], "contents_unavailable")

    def test_energy_quantity_roles_distinguish_reassignment_from_equivalent_wording(self):
        source = "In a changed case a third battery takes in 50 kWh and returns 40 kWh."
        cite_measured_values("The third battery receives 50 kWh and delivers 40 kWh.",
                             [source], role_check=True)
        for claim, reason in (
            ("The third battery takes in 40 kWh and returns 50 kWh.", "input contradicts"),
            ("The fourth battery takes in 50 kWh and returns 40 kWh.", "not the entity"),
            ("The third battery takes in 50 kWh and returns 41 kWh.", "does not contain 41"),
            ("The third battery takes in 50 kW and returns 40 kWh.", "does not contain 50 kW"),
        ):
            with self.subTest(claim=claim), self.assertRaisesRegex(ValueError, reason):
                cite_measured_values(claim, [source], role_check=True)
        cite_measured_values("Tank B uses 18 kWh and delivers 13 kWh.",
                             ["Tank B receives 18 kWh and returns 13 kWh."], role_check=True)
        cite_measured_values("Some light reaches the wall.", ["Some rays pass."], role_check=True)

    def test_retain_only_referenced_verbatim_caller_facts(self):
        from briefgen.workflow import retain_referenced_caller_facts
        given = {"id": "test", "status": "hypothetical", "text": "The pump drew 16 W."}
        claim = {"id": "example-givens-1", "scope": "Verbatim caller-supplied hypothetical worked example",
                 "evidence_ids": ["test"], "proposition": given["text"], "requirements": ["trial"]}
        section = {"fact_ids": ["example-givens-1"]}
        brief = {"facts": [], "introduction": section, "steps": [], "conclusion": section, "terms": [],
                 "visible_relationships": [], "transfer": section}
        for candidate, expected in ((claim, [claim]), ({**claim, "proposition": "The pump drew 32 W."}, [])):
            fixed = retain_referenced_caller_facts(brief, {"facts": [candidate]},
                                                   {"material": [given]}, [{"id": "trial"}])
            self.assertEqual(fixed["facts"], expected)
    def test_explanation_repair_only_adds_supported_reference(self):
        from briefgen.workflow import repair_explanation_refs
        detail = {"id": "intro", "explanation": "The larger pump drew 16 W.", "fact_ids": ["principle"]}
        content = {"introduction": detail, "steps": [], "conclusion": {"id": "end", "explanation": "Compare it.",
                                                     "fact_ids": ["principle"]},
                   "example": {"origin": ["trial"], "steps": ["intro"], "scenario": "Compare the trial.",
                               "assumptions": "Same boundary", "result": "More power", "limits": "One trial"},
                   "derivations": [],
                   "facts": [{"id": "principle", "proposition": "The trials compare power.", "requirements": ["test"],
                              "evidence_ids": ["principle-source"]}]}
        packet = {"request": {"material": [{"id": "trial", "status": "hypothetical",
                                          "text": "The larger pump drew 16 W."}]},
                  "passages": [{"id": "principle-source", "quote": "Power is measured in watts."}]}

        def select(name, skill, needs, schema, tokens):
            self.assertEqual(needs["intro"]["candidate_facts"], {"example-givens-1": detail["explanation"]})
            return {"intro": {"example-givens-1": "supports_measurement"}}
        updated = repair_explanation_refs(content, packet, select, 1)
        self.assertEqual(updated["introduction"]["explanation"], detail["explanation"])
        self.assertEqual(updated["introduction"]["fact_ids"], ["principle", "example-givens-1"])
        self.assertEqual(updated["conclusion"], content["conclusion"])
    def test_prose_must_cite_the_measurement_even_when_its_fact_exists(self):
        from briefgen.contracts import verify_prose_measurements
        facts = {"rule": {"evidence_ids": ["definition"]}, "reading": {"evidence_ids": ["observed"]}}
        scene = {"id": "example", "explanation": "In this trial the lamp drew 16 W.", "fact_ids": ["rule"]}
        content = {"introduction": scene, "steps": [], "conclusion": {"fact_ids": []},
                   "terms": [], "visible_relationships": [], "transfer": {"fact_ids": []}}
        origins = {"definition": "The metric divides output by input.", "observed": "The lamp drew 16 W."}
        with self.assertRaisesRegex(ValueError, "example:.*16 W"):
            verify_prose_measurements(content, facts, origins, {})
        scene["fact_ids"].append("reading")
        verify_prose_measurements(content, facts, origins, {})
    def test_an_echoed_equality_is_verified_not_discarded(self):
        from briefgen.contracts import check_equation
        self.assertEqual(check_equation("40/50 = 0.8", "0.8").strip(), "40/50")
        self.assertEqual(check_equation("3/8 * 100", "37.5%"), "3/8 * 100")
        with self.assertRaisesRegex(ValueError, "disagree"):
            check_equation("40/50 = 0.9", "0.8")
        self.assertEqual(check_equation("(40 kWh / 50 kWh) * 100", "80%"), "(40 kWh / 50 kWh) * 100")
        check_equation("(1 MWh / 2000 kWh) * 100", "50%")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            check_equation("(40 kW / 50 kWh) * 100", "80%")
        with self.assertRaisesRegex(ValueError, "zero"):
            check_equation("(40 kWh / 0 kWh) * 100", "80%")
    def test_transfer_repair_uses_only_cited_measurements(self):
        from briefgen.workflow import repair_transfer_question
        request = {"question": "Why does the flow change?", "material": [
            {"id": "example", "status": "hypothetical", "text": "The changed trial used 16 W."}]}
        content = {"facts": [{"id": "case", "proposition": "The changed trial used 16 W.",
                              "evidence_ids": ["example"]}], "derivations": [],
                   "transfer": {"question": request["question"]}, "other": "Keep this."}
        packet = {"request": request, "passages": []}
        accepted = {"question": "What changes at 16 W?", "answer": "Flow slows.",
                    "reasoning": "This is the lower setting.", "fact_ids": ["case"]}
        good = repair_transfer_question(content, packet, lambda *args: accepted, 1)
        self.assertEqual(good, {**content, "transfer": accepted})
        with self.assertRaisesRegex(ValueError, "32 W"):
            repair_transfer_question(
                content, packet, lambda *args: {**accepted, "question": "What changes at 32 W?"}, 1)
        def choose(name, *args):
            if name == "transfer-case-01":
                return {"changed_case_id": "example"}
            return {**accepted, "question": "Which setup draws more power?"}
        with self.assertRaisesRegex(ValueError, "stated quantities from example"):
            repair_transfer_question(content, packet, choose, 1, bind_case=True)
        def isolate(name, skill, data, schema, tokens):
            if name == "transfer-case-01":
                return {"changed_case_id": "example"}
            self.assertNotIn("previous", data)
            self.assertEqual(data["givens"], "The changed trial used 16 W.")
            return {**accepted, "question": "How does the change affect flow?"}
        isolated = repair_transfer_question(content, packet, isolate, 1, focused=True,
                                            bind_case=True, isolate=True)
        self.assertEqual(isolated["transfer"]["question"],
                         "The changed trial used 16 W. How does the change affect flow?")

    def test_explicit_case_can_be_retained_without_inventing_a_fact(self):
        from briefgen.workflow import repair_transfer_question
        case = {"id": "trial", "status": "hypothetical", "text": "The second test used 16 W."}
        packet = {"request": {"question": "Why does flow change?", "material": [case]},
                  "requirements": [{"id": "practice"}], "passages": []}
        content = {"facts": [{"id": "rule", "proposition": "Flow can change with power.", "evidence_ids": []}],
                   "derivations": [], "transfer": {"question": "How does flow change?", "fact_ids": ["old-case-id"]}}

        def call(name, skill, data, schema, tokens):
            if name == "transfer-case-01":
                return {"changed_case_id": "trial", "requirement_id": "practice"}
            example = next(row for row in data["facts"] if row["id"] != "rule")
            self.assertEqual(example["proposition"], case["text"])
            self.assertEqual(example["evidence_ids"], ["trial"])
            return {"question": "What happens in the second test?", "answer": "The flow changes.",
                    "reasoning": "The test changes the power.", "case_fact_id": example["id"], "fact_ids": ["rule"]}

        updated = repair_transfer_question(content, packet, call, 1, focused=True, bind_case=True, isolate=True,
                                           require_case_fact=True, retain_caller_case=True)
        self.assertEqual(updated["facts"][0], content["facts"][0])
        self.assertEqual(updated["facts"][1]["requirements"], ["practice"])
    def test_citation_repair_does_not_rewrite_prose_or_offer_unverified_inputs(self):
        from briefgen.workflow import repair_measurement_refs

        content = {"facts": [{"id": "fact", "proposition": "Device A takes in 100 kWh.",
                              "scope": "hypothetical", "evidence_ids": ["definition"]}]}
        packet = {"passages": [{"id": "definition", "quote": "Efficiency is a ratio."}],
                  "request": {"material": [{"id": "example", "text": "Device A takes in 100 kWh.",
                                            "status": "hypothetical"},
                                           {"id": "lead", "text": "100 kWh", "status": "lead"}]}}

        def select(name, skill, affected, schema, tokens):
            self.assertEqual(set(affected["fact"]["candidates"]), {"example"})
            return {"fact": ["example"]}

        updated = repair_measurement_refs(content, packet, select, 1)
        self.assertEqual(updated["facts"][0]["proposition"], content["facts"][0]["proposition"])
        self.assertEqual(updated["facts"][0]["evidence_ids"], ["definition", "example"])

    def test_a_reference_on_the_same_topic_is_not_an_operand_source(self):
        claim = "The first device takes in 100 kWh."
        with self.assertRaisesRegex(ValueError, "100 kWh"):
            cite_measured_values(claim, ["Efficiency divides returned energy by input."])
        with self.assertRaisesRegex(ValueError, "100 kWh"):
            cite_measured_values(claim, ["The device is rated at 100 kW."])
        with self.assertRaisesRegex(ValueError, "candidate origins: hypothetical-cycle"):
            cite_measured_values(claim, ["The device is rated at 100 kW."],
                                 available={"hypothetical-cycle": "The device takes in 100 kWh."})
        cite_measured_values(claim, ["This hypothetical device takes in 100 kWh."])

    def test_numbered_steps_bind_example_and_glossary_to_same_text(self):
        disclosure = {"explanation": "The supported explanation.", "fact_ids": ["fact"]}
        raw = {"introduction": disclosure, "steps": [{**disclosure, "requires_steps": [0]}],
               "conclusion": {**disclosure, "requires_steps": [1]}, "terms": [{"first_step": 1}],
               "example": {"steps": [1]}}
        body = numbered_content(raw)
        self.assertEqual(body["steps"][0]["requires"], ["intro"])
        self.assertEqual(body["terms"][0]["first_step"], body["example"]["steps"][0])
        raw["conclusion"]["requires_steps"] = [8]
        with self.assertRaisesRegex(ValueError, "not in the explanation"):
            numbered_content(raw)
    def test_a_cited_fact_is_not_a_prerequisite_until_an_earlier_step_uses_it(self):
        setup = {"id": "intro", "requires": [], "fact_ids": ["measurement"]}
        result = {"id": "result", "requires": ["measurement"], "fact_ids": ["outcome"]}
        facts = dict.fromkeys(("measurement", "outcome"))
        verify_teaching_order([setup, result], facts)
        with self.assertRaisesRegex(ValueError, "missing or occurs later"):
            verify_teaching_order([result, setup], facts)
    def test_scoped_reported_arithmetic_is_checked_exactly(self):
        good, bad = stated_percentages("(48 kWh / 60 kWh) * 100 = 80%; 75/100 = 95%")
        self.assertEqual(good["calculated_percent"], "80")
        self.assertTrue(good["valid"])
        self.assertFalse(bad["valid"])

    def test_percent_comparison_checks_unit_scale_and_dimension(self):
        cases = ("1 MWh / 2 kWh = 50%", "1 MWh / 2000 kWh = 50%",
                 "48 kW / 60 kWh = 80%", "32 W / 40 W = 80%", "32 W / 40 = 80%")
        self.assertEqual([check["valid"] for case in cases for check in stated_percentages(case)],
                         [False, True, False, True, False])
    def test_model_can_only_cite_real_evidence_or_a_calculation_slot(self):
        packet = {"passages": [{"id": "passage-seven"}], "requirements": [{"id": "objective"}],
                  "request": {"material": [{"id": "given", "status": "approved"},
                                           {"id": "unverified", "status": "lead"}]}}
        props = bound_content_schema(packet)["properties"]
        fact = props["facts"]["items"]["properties"]
        self.assertIn("given", fact["evidence_ids"]["items"]["enum"])
        self.assertNotIn("unverified", fact["evidence_ids"]["items"]["enum"])
        self.assertIn("calc-1", fact["evidence_ids"]["items"]["enum"])
        self.assertNotIn("enum", props["transfer"]["properties"]["fact_ids"]["items"])

    def test_author_and_precomputed_results_use_the_same_unclaimed_ids(self):
        from briefgen.quantity_roles import round_trip_derivations
        from briefgen.speed_cases import speed_derivations

        for prepare, rule, case in (
            (speed_derivations, "Average speed is the distance traveled divided by the time during which "
                                "the motion occurs.", "Elm travels 8 km in 30 minutes."),
            (round_trip_derivations, "RTE is the ratio of net energy that is discharged to the net energy used "
                                     "to charge it.", "Tank A receives 20 kWh and delivers 12 kWh."),
        ):
            packet = {"request": {"material": [
                           {"id": "calc-1", "text": "Unverified.", "status": "lead"},
                           {"id": "calc-2", "text": case, "status": "hypothetical"}]},
                      "requirements": [{"id": "method"}], "passages": [{"id": "calc-3", "quote": rule}]}
            props = bound_content_schema(packet)["properties"]
            slots = props["derivations"]["items"]["properties"]["id"]["enum"]
            self.assertEqual(slots, tuple(f"calc-{n}" for n in range(4, 12)))
            refs = props["facts"]["items"]["properties"]["evidence_ids"]["items"]["enum"]
            self.assertEqual(refs, ("calc-3", "calc-2", *slots))
            derivations, examples = prepare(packet)
            self.assertEqual(derivations[0]["id"], slots[0])
            self.assertEqual(derivations[0]["operands"], ["calc-2"])
            self.assertEqual(examples[0]["calculation"], slots[0])

    def test_native_excerpts_skip_caller_ids(self):
        from briefgen.workflow import add_passage

        rows = []
        for quote in ("One sample came from the first pond.", "Another sample came from the second pond."):
            add_passage(rows, "source", quote, 0, quote, ["rule"], {"rule": "Which sample?"},
                        reserved={"passage-1", "passage-3"})
        self.assertEqual([r["id"] for r in rows], ["passage-2", "passage-4"])

    def test_transfer_cannot_simply_repeat_the_opening_question(self):
        with self.assertRaisesRegex(ValueError, "repeats"):
            reject_echoed_transfer("Why is the shadow soft?", "Why is the shadow soft?")
        reject_echoed_transfer("Why is the shadow soft?", "What changes if only the center of the lamp shines?")

    def test_vague_request_requires_caller_but_public_unknown_does_not(self):
        self.assertIsNotNone(missing_decision({"audience": "Everyone", "prior": "unknown",
                                               "objective": "Learn about batteries"}))
        self.assertIsNone(missing_decision({"audience": "Photographers", "prior": "See shadows",
                                           "objective": "Explain why the shadow edge softens"}))

    def test_generation_compatibility_preserves_full_validation(self):
        self.assertNotIn("pattern", generation_schema(TEXT))
        with self.assertRaises(ValueError):
            validate(TEXT, "   ")

    def test_passage_candidates_keep_original_offsets_and_conditions(self):
        text = ("Index of experiments.\n\nThe comparison uses the same inlet pressure "
                "before and after the valve changes. No other setting changes.\n\nCopyright notice.")
        assignment = {"searches": ["inlet pressure", "valve comparison"],
                      "requirements": [{"question": "Which conditions were held fixed?"}]}
        best = candidate_passages(text, assignment)[0]
        self.assertIn("same inlet pressure", best["quote"])
        self.assertEqual(best["quote"], text[best["offset"]:best["offset"] + len(best["quote"])])

    def test_sentence_windows_recover_a_mechanism_beyond_the_line_prefix(self):
        text = ("A source describes the equipment. " + "Background notes for the reader. " * 20
                + "The regulator blocks flow while the downstream pressure remains above its target. "
                  "The regulator opens when the downstream pressure falls below its target.")
        assignment = {"searches": ["regulator blocks pressure"], "requirements": []}
        result = candidate_passages(text, assignment, diversify=True)
        self.assertTrue(any("regulator blocks flow" in row["quote"] for row in result))
        for row in result:
            self.assertEqual(row["quote"], text[row["offset"]:row["offset"] + len(row["quote"])])

    def test_warm_cache_requires_live_search_and_document(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            cache = out / "retrieval"
            cache.mkdir()
            save(cache / "r1-01.json", {"action": "wikimedia", "input": "public question",
                                       "result": {"pages": [], "requests": 1}})
            save(cache / "r1-02.json", {"action": "document", "input": "https://example.org",
                                       "result": {"text": "previously retrieved", "requests": 1}})
            with patch("briefgen.workflow.broker", return_value={"error": "offline", "requests": 0}):
                with self.assertRaisesRegex(Stop, "live search"):
                    confirm_live(out)
            with patch("briefgen.workflow.broker", side_effect=[{"requests": 1}, {"error": "offline"}]):
                with self.assertRaisesRegex(Stop, "live document"):
                    confirm_live(out)
