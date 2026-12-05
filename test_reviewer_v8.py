import unittest

from briefgen.reviewer_v8 import (_quote_key, _span_texts, _verify_derivation,
                                  check_facts, check_prose, uncovered_terms)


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

    def test_case_and_punctuation_do_not_break_exactness(self):
        result = {
            "claims": [{"location": "steps/0", "sentence_index": 0,
                        "quote": "a larger second moment of area reduces deflection",
                        "material": True, "fact_ids": ["f1"], "spans": ["d1"],
                        "support_quotes": [{"span": "d1",
                                            "quote": "a larger second moment of area reduces deflection"}],
                        "verdict": "supported", "derivation": None, "reasoning": "ok"}],
            "findings": [],
        }
        findings, errors = check_prose(PACKET, BRIEF, prose_group(), result)
        self.assertFalse(findings)
        self.assertFalse(errors)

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


if __name__ == "__main__":
    unittest.main()
