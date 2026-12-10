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
        with self.assertRaisesRegex(ValueError, "unauthorized or ambiguous source"):
            parse_findings("MATERIAL|conclusion[0]|s2|Wrong scope.|Use the recorded scope.", self.packet)
        self.assertEqual(decide([{"verified": False, "findings": []}]), "incomplete")
        self.assertEqual(decide([{"verified": True, "findings": parse_findings("WITHHOLD|Unknown comparator.",
                                                                             self.packet)}]), "withhold")
        self.assertFalse(applicable("worked_examples", self.packet))
        self.assertTrue(applicable("quantitative_relationships", self.packet))
        self.packet["complete_brief"]["transfer"] = {"question": "What changes?"}
        self.assertTrue(applicable("worked_examples", self.packet))

    def test_document_alias_cannot_choose_between_or_authorize_excerpts(self):
        packet = {
            "citation_map": {"conclusion[0]": {"direct": ["s1"]}},
            "retained_excerpts": [{"id": "s1", "source_id": "record-s1", "quote": "Original scale."}],
        }
        response = "MATERIAL|conclusion[0]|record-s1|The map scale changed.|Use the doubled distance."
        finding, = parse_findings(response, packet)
        self.assertEqual((finding["source"], finding["reported_source"]), ("s1", "record-s1"))
        packet["retained_excerpts"].append({"id": "s2", "source_id": "record-s1", "quote": "Other text."})
        with self.assertRaisesRegex(ValueError, "unauthorized or ambiguous"):
            parse_findings(response, packet)
        packet["retained_excerpts"].pop()
        packet["citation_map"]["conclusion[0]"]["direct"] = []
        with self.assertRaisesRegex(ValueError, "unauthorized or ambiguous"):
            parse_findings(response, packet)

    def test_citation_fragment_records_exact_source_offsets_without_recopying(self):
        from scripts.research_historical_ablation import with_fragments

        model_packet, fragments = with_fragments(self.packet)
        self.assertEqual(model_packet["complete_brief"], self.packet["complete_brief"])
        self.assertEqual(model_packet["retained_excerpts"][0]["fragments"][0]["id"], "s2:1")
        line = "CITATION|conclusion[0]|s2|s2:1|The schedule supports Sunday closure."
        finding, = parse_findings(line, self.packet, fragments=fragments)
        self.assertEqual(finding["witness_offsets"], (0, 33))
        fragments["s2:1"]["span"] = "other"
        with self.assertRaisesRegex(ValueError, "not bound"):
            parse_findings(line, self.packet, fragments=fragments)
