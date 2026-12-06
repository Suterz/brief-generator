import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from briefgen import reviewer_v8
from briefgen.reviewer_v8 import (_contract_corrections, _quote_key, _span_texts,
                                  _verify_derivation, check_facts, check_prose,
                                  uncovered_terms)


PACKET = {
    "passages": [
        {"id": "d1", "quote": "A larger second moment of area reduces deflection at a fixed moment.",
         "before_quote": "", "after_quote": ""},
        {"id": "d2", "quote": "Bending stress is M y / I.", "before_quote": "", "after_quote": ""},
    ],
    "material": [],
}
BRIEF = {
    "content": {
        "facts": [
            {"id": "f1", "proposition": "A larger second moment of area reduces deflection.",
             "evidence_ids": ["d1"]},
        ],
        "derivations": [],
    }
}


def review_fixture():
    brief = {"content": {
        "facts": [{"id": "f1", "proposition": "A larger second moment of area reduces deflection.",
                   "scope": "A beam at a fixed moment.", "evidence_ids": ["d1"],
                   "requirements": []}],
        "introduction": {"id": "intro",
                         "explanation": "A larger second moment of area reduces deflection.",
                         "fact_ids": ["f1"]},
        "steps": [],
        "conclusion": {"id": "end", "explanation": "So the beam deflects less.",
                       "fact_ids": ["f1"]},
        "derivations": [], "visible_relationships": [],
    }}
    pack = {"sources": [{"id": "s1", "publisher": "Test", "url": "https://example.test"}],
            "passages": [{"id": "d1", "source_id": "s1",
                          "quote": "A larger second moment of area reduces deflection."}],
            "material": []}
    good_facts = {"assessments": {"f1": {
        "spans": ["d1"],
        "support_quotes": [{"span": "d1",
                             "quote": "A larger second moment of area reduces deflection."}],
        "verdict": "supported", "derivation": None, "reasoning": "The span states it."}},
        "findings": []}
    good_prose = {"claims": [
        {"location": "introduction", "sentence_index": 0,
         "quote": "A larger second moment of area reduces deflection.", "material": True,
         "fact_ids": ["f1"], "spans": ["d1"],
         "support_quotes": [{"span": "d1", "quote": "A larger second moment of area"}],
         "verdict": "supported", "derivation": None, "reasoning": "Directly stated."},
        {"location": "conclusion", "sentence_index": 0,
         "quote": "So the beam deflects less.", "material": True,
         "fact_ids": ["f1"], "spans": ["d1"],
         "support_quotes": [{"span": "d1", "quote": "reduces deflection"}],
         "verdict": "supported", "derivation": None, "reasoning": "Follows the stated effect."},
    ], "findings": []}
    request = {"question": "Why does the beam deflect less?", "audience": "students"}
    return brief, pack, request, good_facts, good_prose


class FakeCall:
    identity = {"model": "fake"}


def prose_group():
    return [{"location": "steps/0", "sentences": ["A larger second moment of area reduces deflection."],
             "fact_ids": ["f1"], "origin_ids": []}]


class ReviewerV8Tests(unittest.TestCase):
    def test_fact_citation_widening_is_flagged(self):
        result = {
            "assessments": {"f1": {"spans": ["d2"],
                                   "support_quotes": [{"span": "d2", "quote": "Bending stress is M y / I."}],
                                   "verdict": "supported", "derivation": None, "reasoning": "ok"}},
            "findings": [],
        }
        findings, errors = check_facts(PACKET, BRIEF, result)
        self.assertTrue(any(item["kind"] == "missing_evidence" and "d2" in item["observation"]
                            for item in findings))
        self.assertFalse(errors)

    def test_supported_fact_without_a_span_is_a_gap(self):
        result = {
            "assessments": {"f1": {"spans": [], "support_quotes": [],
                                   "verdict": "supported", "derivation": None, "reasoning": "ok"}},
            "findings": [],
        }
        findings, errors = check_facts(PACKET, BRIEF, result)
        self.assertTrue(any(item["kind"] == "missing_evidence" for item in findings))
        self.assertFalse(errors)

    def test_supported_fact_needs_an_exact_quote(self):
        result = {
            "assessments": {"f1": {"spans": ["d1"], "support_quotes": [],
                                   "verdict": "supported", "derivation": None, "reasoning": "ok"}},
            "findings": [],
        }
        findings, errors = check_facts(PACKET, BRIEF, result)
        self.assertFalse(findings)
        self.assertTrue(any("no exact support quotation" in item["observation"] for item in errors))

    def test_prose_citation_gap_is_flagged(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "A larger second moment of area reduces deflection.",
                        "fact_ids": ["f1"], "spans": ["d2"], "support_quotes": [],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertTrue(any(item["kind"] == "missing_evidence" for item in findings))
        self.assertTrue(any("no exact support quotation" in item["observation"] for item in errors))

    def test_claim_may_reuse_a_fact_from_an_earlier_section(self):
        group = [{"location": "steps/0", "sentences": ["A larger second moment of area reduces deflection."],
                  "fact_ids": [], "origin_ids": []}]
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "A larger second moment of area reduces deflection.",
                        "material": True, "fact_ids": ["f1"], "spans": ["d1"],
                        "support_quotes": [{"span": "d1", "quote": "A larger second moment of area"}],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, group, result)
        self.assertFalse(findings)
        self.assertFalse(errors)

    def test_unknown_fact_id_is_a_contract_error(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "A larger second moment of area reduces deflection.",
                        "material": True, "fact_ids": ["f9"], "spans": ["d1"],
                        "support_quotes": [{"span": "d1", "quote": "A larger second moment of area"}],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertTrue(any("not declared for this section" in item["observation"] for item in errors))

    def test_ocr_single_letter_noise_does_not_break_exactness(self):
        self.assertEqual(_quote_key("we can \u25a0g efficiently transfer"),
                         _quote_key("we can efficiently transfer"))

    def test_unreviewed_sentence_is_a_contract_error(self):
        result = {"claims": [], "findings": []}
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertFalse(findings)
        self.assertTrue(any("not audited" in item["observation"] for item in errors))

    def test_quote_must_be_exact(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "larger second moment reduces deflection",
                        "fact_ids": ["f1"], "spans": ["d1"], "support_quotes": [],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertTrue(any("not an exact substring" in item["observation"] for item in errors))

    def test_preserves_case_and_allows_an_exact_fragment_without_the_final_period(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                         "quote": "A larger second moment of area reduces deflection",
                        "material": True, "fact_ids": ["f1"], "spans": ["d1"],
                        "support_quotes": [{"span": "d1",
                                             "quote": "A larger second moment of area reduces deflection"}],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertFalse(findings)
        self.assertFalse(errors)
        result["claims"][0]["quote"] = result["claims"][0]["quote"].lower()
        _, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertTrue(errors)

    def test_correct_claim_passes(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "A larger second moment of area reduces deflection.",
                        "material": True,
                        "fact_ids": ["f1"], "spans": ["d1"],
                        "support_quotes": [{"span": "d1",
                                            "quote": "A larger second moment of area reduces deflection"}],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertFalse(findings)
        self.assertFalse(errors)

    def test_material_claim_needs_a_citation(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "A larger second moment of area reduces deflection.",
                        "material": True, "fact_ids": [], "spans": [], "support_quotes": [],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertFalse(findings)
        self.assertTrue(any("no cited fact or span" in item["observation"] for item in errors))

    def test_cited_span_is_the_quote_not_the_context(self):
        packet = {"passages": [{"id": "d1", "quote": "Cited words.",
                                "before_quote": "before ", "after_quote": " uncited tail"}],
                  "material": []}
        self.assertEqual(_span_texts(packet), {"d1": "Cited words."})

    def test_prompt_passage_omits_adjacent_context(self):
        from briefgen.reviewer_v8 import _review_passage
        row = {"id": "d1", "source_id": "s1", "quote": "Cited.",
               "before_quote": "before ", "after_quote": " after"}
        self.assertEqual(_review_passage(row), {"id": "d1", "source_id": "s1", "quote": "Cited."})

    def test_uncovered_terms_names_what_the_quote_lacks(self):
        fact = {"proposition": "Planes retain true size and shape while curved planes look foreshortened.",
                "evidence_ids": ["d1"]}
        texts = {"d1": "Planes parallel to the picture plane are shown."}
        terms = uncovered_terms(fact, texts)
        self.assertIn("retain", terms)
        self.assertIn("foreshortened", terms)
        self.assertNotIn("plane", terms)

    def test_qualitative_derivation_needs_cited_premises(self):
        ok, _ = _verify_derivation(
            "The corrugation raises material away from the neutral axis, so I increases.", [], ["d1"])
        self.assertTrue(ok)
        ok, _ = _verify_derivation("The corrugation raises material away from the neutral axis.", [], [])
        self.assertFalse(ok)

    def test_arithmetic_verified(self):
        ok, _ = _verify_derivation("444/495 = 89.696...%", [])
        self.assertTrue(ok)
        ok, _ = _verify_derivation("444/495 = 89.7%", [])
        self.assertTrue(ok)
        ok, _ = _verify_derivation("2 + 2 = 5", [])
        self.assertFalse(ok)
        ok, _ = _verify_derivation("larger I therefore lowers stress", [])
        self.assertFalse(ok)

    def test_contract_corrections_name_the_exact_text(self):
        errors = [{"kind": "reviewer_contract", "location": "facts/f1",
                   "observation": "support quote is not an exact substring of d1",
                   "span": "d1", "rejected_quote": "paraphrase",
                   "exact_text": "The exact span text."}]
        self.assertEqual(_contract_corrections(errors), [{
            "location": "facts/f1",
            "problem": "support quote is not an exact substring of d1",
            "rejected_quote": "paraphrase",
            "exact_text": "The exact span text.",
            "span": "d1",
        }])

    def test_bad_fact_quote_earns_one_targeted_retry(self):
        brief, pack, request, good_facts, good_prose = review_fixture()
        bad_facts = {"assessments": {"f1": {
            "spans": ["d1"],
            "support_quotes": [{"span": "d1",
                                 "quote": "larger second moment reduces deflection"}],
            "verdict": "supported", "derivation": None, "reasoning": "Paraphrase."}},
            "findings": []}
        calls = []

        def facts(*args, **kwargs):
            calls.append(kwargs)
            return bad_facts if len(calls) == 1 else good_facts

        with TemporaryDirectory() as directory, \
                mock.patch.object(reviewer_v8, "_review_facts", side_effect=facts), \
                mock.patch.object(reviewer_v8, "_review_prose", return_value=good_prose):
            record = reviewer_v8.review_bundle(Path(directory), FakeCall(), request, {}, pack, brief, "test")
        self.assertEqual(record["status"], "accept")
        self.assertEqual(record["contract_retries"], 1)
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1]["corrections"])
        self.assertEqual(calls[1]["corrections"][0]["span"], "d1")
        self.assertIn("exact_text", calls[1]["corrections"][0])

    def test_bad_prose_quote_earns_one_targeted_retry(self):
        brief, pack, request, good_facts, good_prose = review_fixture()
        bad_prose = {"claims": [{
            "location": "introduction", "sentence_index": 0,
            "quote": "larger second moment reduces deflection", "material": True,
            "fact_ids": ["f1"], "spans": ["d1"], "support_quotes": [],
            "verdict": "supported", "derivation": None, "reasoning": "Paraphrase."}],
            "findings": []}
        calls = []

        def prose(*args, **kwargs):
            calls.append(kwargs)
            return bad_prose if len(calls) == 1 else good_prose

        with TemporaryDirectory() as directory, \
                mock.patch.object(reviewer_v8, "_review_facts", return_value=good_facts), \
                mock.patch.object(reviewer_v8, "_review_prose", side_effect=prose):
            record = reviewer_v8.review_bundle(Path(directory), FakeCall(), request, {}, pack, brief, "test")
        self.assertEqual(record["status"], "accept")
        self.assertEqual(record["contract_retries"], 1)
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1]["corrections"])
        self.assertIn("exact_text", calls[1]["corrections"][0])

    def test_contract_retry_is_bounded(self):
        brief, pack, request, _, good_prose = review_fixture()
        bad_facts = {"assessments": {"f1": {
            "spans": ["d1"],
            "support_quotes": [{"span": "d1", "quote": "paraphrase"}],
            "verdict": "supported", "derivation": None, "reasoning": "Paraphrase."}},
            "findings": []}
        calls = []

        def facts(*args, **kwargs):
            calls.append(kwargs)
            return bad_facts

        with TemporaryDirectory() as directory, \
                mock.patch.object(reviewer_v8, "_review_facts", side_effect=facts), \
                mock.patch.object(reviewer_v8, "_review_prose", return_value=good_prose):
            record = reviewer_v8.review_bundle(Path(directory), FakeCall(), request, {}, pack, brief, "test")
        self.assertEqual(record["status"], "reviewer_error")
        self.assertEqual(len(calls), 2)
        self.assertEqual(record["contract_retries"], 1)

    def test_fact_corrections_reach_the_packet(self):
        brief, pack, request, good_facts, _ = review_fixture()
        packet = reviewer_v8.build_packet(request, pack, brief)
        corrections = [{"location": "facts/f1", "problem": "bad quote", "exact_text": "Span text."}]
        seen = {}

        def call(name, skill, sent, schema, tokens):
            seen.update(sent)
            return good_facts

        with TemporaryDirectory() as directory:
            reviewer_v8._review_facts(Path(directory), call, packet, brief, "test",
                                      corrections=corrections)
        self.assertEqual(seen["contract_corrections"], corrections)

    def test_prose_corrections_reach_the_packet(self):
        brief, pack, request, _, good_prose = review_fixture()
        packet = reviewer_v8.build_packet(request, pack, brief)
        group = reviewer_v8.sections_for(brief)[:1]
        corrections = [{"location": "introduction[0]", "problem": "bad quote",
                        "exact_text": "Exact sentence."}]
        seen = {}

        def call(name, skill, sent, schema, tokens):
            seen.update(sent)
            return good_prose

        with TemporaryDirectory() as directory:
            reviewer_v8._review_prose(Path(directory), call, packet, group, 0, "test",
                                      corrections=corrections)
        self.assertEqual(seen["contract_corrections"], corrections)

    def test_split_result_sees_case_setup_without_treating_it_as_evidence(self):
        brief, pack, request, _, _ = review_fixture()
        brief["content"]["example"] = {
            "scenario": "Two containers let water out.",
            "assumptions": "Both start full.",
            "result": "The wider container empties sooner.",
            "limits": "The outlet dimensions are unspecified.",
            "steps": [], "origin": [],
        }
        packet = reviewer_v8.build_packet(request, pack, brief)
        group = [section for section in reviewer_v8.sections_for(brief)
                 if section["location"] == "example/result"]
        sent = reviewer_v8._group_packet(packet, group, packet["texts"])
        self.assertEqual(sent["case_context"]["example"], brief["content"]["example"])
        self.assertEqual([row["location"] for row in sent["sections"]], ["example/result"])
        self.assertEqual(sent["evidence_ids"], [])
        groups = reviewer_v8.group_sections(reviewer_v8.sections_for(brief), packet["texts"],
                                           packet["facts_by_id"])
        self.assertIn(group, groups)

    def test_case_condition_requires_an_exact_setup_witness(self):
        brief, pack, request, _, _ = review_fixture()
        brief["content"]["example"] = {
            "scenario": "Two tanks start full.",
            "assumptions": "Their outlet dimensions are unknown.",
            "result": "The wider tank empties sooner.",
            "limits": "", "steps": [], "origin": [],
        }
        packet = reviewer_v8.build_packet(request, pack, brief)
        group = [row for row in reviewer_v8.sections_for(brief)
                 if row["location"] == "example/result"]
        claim = {"location": "example/result", "sentence_index": 0,
                 "quote": "The wider tank empties sooner.", "fact_ids": [], "spans": [],
                 "support_quotes": [], "verdict": "unsupported", "material": True,
                 "case_condition": {"status": "missing", "condition": "equal outlet areas",
                                    "case_quote": ""}}
        result = {"claims": [claim], "findings": []}
        findings, errors = check_prose(packet, brief, group, result)
        self.assertEqual(errors, [])
        self.assertEqual(len(findings), 1)
        self.assertIn("equal outlet areas", findings[0]["observation"])
        claim["case_condition"].update(status="established", case_quote="Same size outlets.")
        _, errors = check_prose(packet, brief, group, result)
        self.assertIn("exact case quotation", errors[0]["observation"])

    def test_prose_split_fallback_records_the_sections(self):
        brief, pack, request, good_facts, good_prose = review_fixture()

        def review(out, call, packet, group, index, label):
            if len(group) > 1:
                raise RuntimeError("context exceeded")
            location = group[0]["location"]
            return {"claims": [row for row in good_prose["claims"]
                               if row["location"] == location], "findings": []}

        with TemporaryDirectory() as directory, \
                mock.patch.object(reviewer_v8, "_review_facts", return_value=good_facts), \
                mock.patch.object(reviewer_v8, "_review_prose", side_effect=review):
            record = reviewer_v8.review_bundle(Path(directory), FakeCall(), request, {}, pack, brief, "test")
        self.assertEqual(record["decision"], "accept")
        self.assertEqual([row["sections"] for row in record["prose"]],
                         [["introduction"], ["conclusion"]])


if __name__ == "__main__":
    unittest.main()
