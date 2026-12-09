from unittest import TestCase

from scripts.research_fixed_findings import applicable, decide, parse_findings


class FixedFindingsTests(TestCase):
    def setUp(self):
        self.packet = {"citation_map": {"conclusion[0]": {"direct": ["s1"]}},
                       "retained_excerpts": [{"id": "s2", "quote": "The library is closed on Sundays."}],
                       "complete_brief": {"example": None, "transfer": None}}

    def test_citation_and_material_findings_have_distinct_dispositions(self):
        citation = parse_findings(
            "CITATION|conclusion[0]|s2|closed on Sundays|Sunday hours require the actual notice.",
            self.packet)
        self.assertEqual(citation[0]["witness_offsets"], (15, 32))
        material = parse_findings("MATERIAL|conclusion[0]|s1|Confuses the result.|Report the measured result.",
                                  self.packet)
        self.assertEqual(decide([{"verified": True, "findings": citation}]), "citation_repair")
        self.assertEqual(decide([{"verified": True, "findings": citation + material}]), "withhold")
        material[0]["location"] = "conclusion[1]"
        self.assertEqual(decide([{"verified": True, "findings": citation + material}]), "material_correction")

    def test_unverified_and_unresolved_tasks_are_not_acceptances(self):
        with self.assertRaisesRegex(ValueError, "not uniquely present"):
            parse_findings("CITATION|conclusion[0]|s2|closed on Tuesdays|Use the notice.", self.packet)
        with self.assertRaisesRegex(ValueError, "unauthorized source"):
            parse_findings("MATERIAL|conclusion[0]|s2|Wrong scope.|Use the recorded scope.", self.packet)
        self.assertEqual(decide([{"verified": False, "findings": []}]), "incomplete")
        self.assertEqual(decide([{"verified": True, "findings": parse_findings("WITHHOLD|Unknown comparator.",
                                                                             self.packet)}]), "withhold")
        self.assertFalse(applicable("worked_examples", self.packet))
        self.assertTrue(applicable("quantitative_relationships", self.packet))
        self.packet["complete_brief"]["transfer"] = {"question": "What changes?"}
        self.assertTrue(applicable("worked_examples", self.packet))
