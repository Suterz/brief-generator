import json
from unittest import TestCase

from jsonschema import Draft202012Validator

from analysis.integrated_grammar import grouped_schema, reply
from briefgen.reviewer_integrated import schema_for
from test_integrated_reviewer import action, attach, rebuild, revision
from test_q8_resolution import LOC


def answer(item, grouped=True):
    return json.loads(reply([item], grouped).split("```json\n")[1].removesuffix("\n```"))


class GrammarTests(TestCase):
    def test_permitted_grounds_depend_on_the_assertion_but_attachments_stay_available(self):
        packet = revision(True).packet
        packet["complete_brief"]["facts"][0]["evidence_ids"] = []
        brief = rebuild(packet)
        old = Draft202012Validator(schema_for(brief))
        grouped = Draft202012Validator(grouped_schema(brief))
        self.assertEqual(brief.authorized("facts/f1"), set())
        self.assertEqual(brief.authorized(LOC), {"s1"})
        for loc in brief.targets:
            for keys in ([], ["s1"], ["s2"], ["s1", "s2"]):
                proposal = action(loc, grounds=keys, replacement="Read the scale.")
                self.assertTrue(old.is_valid(answer(proposal, False)))
                self.assertEqual(grouped.is_valid(answer(proposal)), set(keys) <= brief.authorized(loc))
        self.assertTrue(grouped.is_valid(answer(attach(LOC))))

    def test_reply_preserves_mixed_actions_and_prints_required_fields_first(self):
        item = {**attach(LOC), "replacement": "Read the scale."}
        original = answer(item, False)["findings"][0]
        grouped = answer(item)["findings"][0]
        self.assertEqual(list(original), ["grounds", "location", "reason", "add_evidence", "replacement"])
        self.assertEqual(list(grouped), ["claim", "reason", "add_evidence", "replacement"])
        claim = grouped.pop("claim")
        self.assertEqual(list(claim), ["address", "grounds"])
        self.assertEqual({**grouped, "location": claim["address"], "grounds": claim["grounds"]}, original)
        self.assertEqual(item, original)

    def test_the_same_attachment_decodes_identically_in_native_member_order(self):
        item = attach(LOC)
        self.assertEqual(list(item["add_evidence"][0]), ["source", "quote"])
        for grouped in (False, True):
            sent = answer(item, grouped)["findings"][0]
            self.assertEqual(list(sent["add_evidence"][0]), ["quote", "source"])
            self.assertEqual(item["add_evidence"], sent["add_evidence"])
        self.assertEqual(list(item["add_evidence"][0]), ["source", "quote"])
