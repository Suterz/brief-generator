from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from analysis.integrated_layout import recover
from analysis.integrated_packet import replay
from briefgen.contracts import digest
from briefgen.review_revision import Revision
from briefgen.reviewer_integrated import PACKET, decide, messages, schema_for
from scripts import research_q8_integrated as study
from test_integrated_reviewer import attach, rebuild, review, revision
from test_q8_resolution import LOC, READING


def submit(rev, *findings, execution=True, unresolved=()):
    answer = {"basis": "The independent record gives 50.", "findings": findings, "unresolved": unresolved}
    return decide(rev, json.dumps(answer), execution=execution, packet_evidence=True)


class PacketTests(TestCase):
    def test_every_authored_field_and_passage_survives(self):
        rev = revision(True)
        self.assertEqual(study.PANELS["science-packet"], study.PANELS["science"])
        packet = json.loads(messages(rev, packet_evidence=True)[1]["content"])
        for k in rev.packet.keys() - {"citation_map", "evidence_rule"}:
            self.assertEqual(packet[k], rev.packet[k])
        self.assertEqual(len(packet["retained_excerpts"]), 2)
        self.assertNotIn("s2", rev.authorized(LOC))
        self.assertNotIn("citation_map", packet)
        self.assertNotIn("evidence_rule", packet)
        self.assertEqual(set(packet["locations"]), rev.targets.keys())
        self.assertTrue(all(v.keys() <= {"starts"} for v in packet["locations"].values()))
        self.assertEqual(packet["locations"][LOC]["starts"], " ".join(READING.split()[:5]))
        item = schema_for(rev, packet_evidence=True)["properties"]["findings"]["items"]
        self.assertEqual(set(item["required"]), {"location", "reason", "replacement"})
        self.assertEqual(item["properties"]["location"]["enum"], list(rev.targets))
        self.assertFalse(item["additionalProperties"])
        self.assertEqual(submit(rev)["decision"], "accept")

    def test_no_new_citations_or_hidden_permissions(self):
        rev = revision()
        change = {"location": LOC, "reason": "Wrong reading.", "replacement": READING}
        result = submit(rev, change)
        self.assertEqual(result["evidence_policy"], PACKET)
        self.assertEqual(result["decision"], "material_correction")
        self.assertEqual(result["candidate"]["authorization_changes"], {})
        after = Revision(result["candidate"]["packet"])
        self.assertEqual(after.targets[LOC].value, READING)
        self.assertEqual(after.packet["retained_excerpts"], rev.packet["retained_excerpts"])
        for invalid in ({"grounds": []}, {"grounds": ["s1"]}, {"add_evidence": []},
                        {"reason": "  "}, {"location": "other"}):
            outcome = submit(rev, change, {**change, **invalid})
            self.assertNotIn("candidate", outcome)
            self.assertFalse(outcome["items"][1]["valid"])
            self.assertEqual(submit(rev, {**change, **invalid})["decision"], "incomplete")
        self.assertEqual(submit(rev, execution=False)["decision"], "incomplete")
        self.assertEqual(submit(rev, change, unresolved=["Which record?"])["decision"], "withhold")
        self.assertEqual(review(rev, change)["decision"], "incomplete")
        self.assertEqual(rev.revision, digest(rev.packet))

    def test_legacy_statement_metadata_has_no_write_channel(self):
        rev = revision(True)
        linked = Revision(review(rev, attach(LOC))["candidate"]["packet"])
        data = json.loads(messages(linked, packet_evidence=True)[1]["content"])
        self.assertEqual(data["statement_citations"], {LOC: ["s2"]})
        self.assertEqual(submit(rev, attach(LOC))["decision"], "incomplete")
        self.assertEqual(submit(linked, attach("steps/0[0]"))["decision"], "incomplete")
        self.assertNotIn("s2", linked.authorized("facts/f2"))
        with self.assertRaisesRegex(ValueError, "cannot attach"):
            rev.apply(rev.revision, [attach(LOC)], packet_evidence=True)

    def test_packet_edits_expire_only_the_changed_assertions_hint(self):
        packet = revision(True).packet
        packet["complete_brief"]["conclusion"]["explanation"] = f"{READING} {READING}"
        neighbor = "conclusion[1]"
        linked = Revision(review(rebuild(packet), attach(LOC), attach(neighbor))["candidate"]["packet"])
        frozen = deepcopy(linked.packet)
        for text, count in (("The scale was checked.", 1), ("The scale was checked. It read 50.", 2)):
            item = {"location": LOC, "reason": "Identify the scale.", "replacement": text}
            candidate = submit(linked, item)["candidate"]
            after = Revision(candidate["packet"])
            affected = [f"conclusion[{i}]" for i in range(count)]
            moved = f"conclusion[{count}]"
            self.assertEqual(candidate["lineage"][LOC], affected)
            self.assertEqual(candidate["lineage"][neighbor], [moved])
            self.assertEqual(candidate["authorization_changes"],
                             {loc: {"added": [], "removed": ["s2"]} for loc in affected})
            self.assertEqual(after.local, {moved: {"sources": ["s2"],
                                                  "target_sha256": after.targets[moved].identity(moved)}})
            self.assertEqual(after.targets[moved].value, READING)
            self.assertEqual(after.origins, linked.origins)
            self.assertEqual(after.content["facts"], linked.content["facts"])
            self.assertEqual(linked.packet, frozen)
        for bad in ("A phrase without a boundary", READING):
            self.assertNotIn("candidate", submit(linked, {**item, "replacement": bad}))
        self.assertIn("ambiguous local citation", review(linked, {**item, "grounds": []})["errors"][0])

    def test_lesson_first_recovers_the_actual_draft_and_local_hints(self):
        rev = revision(True)
        linked = Revision(review(rev, attach(LOC))["candidate"]["packet"])
        policy, user = messages(linked, lesson_first=True, packet_evidence=True)
        original, before = messages(linked, packet_evidence=True)
        self.assertEqual(policy, original)
        data = json.loads(user["content"])
        self.assertEqual(data["locations"], json.loads(before["content"])["locations"])
        self.assertEqual(data["authoring_record"]["statement_citations"], {LOC: ["s2"]})
        self.assertEqual(list(data)[:3], ["original_request", "complete_brief", "authoring_record"])
        rule = linked.packet["evidence_rule"]
        restored = recover(user, legacy_rule=rule)
        self.assertEqual((restored.revision, restored.packet), (linked.revision, linked.packet))
        for kind in ("starts", "extra", "missing", "stale", "plan", "access"):
            bad = deepcopy(data)
            if kind == "starts":
                bad["locations"][LOC]["starts"] = "Other value."
            elif kind == "extra":
                bad["locations"][LOC]["direct"] = ["s2"]
            elif kind == "missing":
                del bad["locations"]["scopes/f1"]
            elif kind == "stale":
                bad["authoring_record"]["statement_citations"][LOC] = ["unknown"]
            elif kind == "plan":
                bad["assignment"] = {"requirements": []}
            else:
                bad["citation_map"] = {}
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                recover({**user, "content": json.dumps(bad)}, legacy_rule=rule)

    def test_lesson_experiment_changes_only_the_user_presentation(self):
        panel = "science-packet-lesson"
        self.assertEqual(study.PANELS[panel], study.PANELS["science-packet"])
        bank = []
        for i, (block, pos) in enumerate(study.PANELS[panel][2]):
            draft = revision(True).packet
            draft["original_request"]["question"] = f"What was reading {i}?"
            bank.append(({"block": block, "position": pos, "case": f"private-{i}"}, rebuild(draft)))
        with patch.object(study, "baseline", return_value=(None, None, set())), \
                patch.object(study, "originals", return_value=bank), \
                patch.object(study, "offline_render", return_value={}):
            left, before, _ = study.prepare(None, None, "science-packet")
            right, after, _ = study.prepare(None, None, panel)
        self.assertEqual(left["sources"], right["sources"])
        self.assertEqual(right["config"]["evidence_policy"], PACKET)
        self.assertTrue(right["config"]["lesson_first"])
        self.assertNotEqual(study.request_order(left), study.request_order(right))
        for label, (wire, rev) in after.items():
            old, _ = before[label]
            self.assertEqual(wire["messages"], messages(rev, packet_evidence=True, lesson_first=True))
            self.assertEqual(wire["messages"][0], old["messages"][0])
            self.assertNotEqual(wire["messages"][1], old["messages"][1])
            self.assertEqual({**wire, "messages": old["messages"]}, old)

    def test_arithmetic_keeps_roles_and_operand_bindings(self):
        before = revision(True).packet
        request = before["original_request"]
        for status in ("lead", "uncertain", "approved", "hypothetical"):
            request["material"].append({"status": status, "id": status, "text": "A reading of 25."})
            before["material_roles"][status] = status
        calc = {"expression": "25*2", "result": "50", "operands": ["s2"]}
        before["complete_brief"]["derivations"] = [dict(calc, id="c", expression="25*1", result="25")]
        rev = rebuild(before)
        schema = schema_for(rev, packet_evidence=True)
        fields = schema["properties"]["findings"]["items"]["properties"]
        self.assertEqual(set(fields["calculation"]["properties"]["operands"]["items"]["enum"]),
                         {"s1", "s2", "approved", "hypothetical"})
        self.assertEqual(json.loads(messages(rev, packet_evidence=True)[1]["content"])["original_request"], request)
        edit = {"location": "derivations/c", "reason": "Double the measurement.", "calculation": calc}
        change = submit(rev, edit)["candidate"]
        self.assertEqual(change["packet"]["checked_calculations"]["c"], "25*2; recomputed result: 50")
        self.assertEqual(change["authorization_changes"], {})
        for invalid in ({"operands": ["approved"]}, {"operands": ["lead"]}, {"operands": []},
                        {"operands": ["s2", "s2"]}, {"result": "51"}, {"expression": "1/0"}):
            self.assertEqual(submit(rev, {**edit, "calculation": {**calc, **invalid}})["decision"], "incomplete")
        for item in ({**edit, "replacement": READING}, {**edit, "location": LOC},
                     {"location": LOC, "reason": "wrong number"}):
            self.assertEqual(submit(rev, item)["decision"], "incomplete")

    def test_projection_cannot_rescue_a_withheld_answer(self):
        rev = revision(True)
        bad = {"grounds": ["s2"], "location": LOC, "reason": "Test.", "replacement": "A reading of 50."}
        answer = json.dumps({"basis": "Test.", "findings": [bad], "unresolved": ["Which record?"]})
        saved = decide(rev, answer, execution=True)
        before = deepcopy(saved)
        result = replay(rev, answer, saved, comparisons=False)
        self.assertEqual((result["original"], result["projected"]), ("incomplete", "withhold"))
        self.assertEqual((result["invalid_before"], result["invalid_after"]), (1, 0))
        self.assertEqual(before, saved)
        with self.assertRaisesRegex(ValueError, "original decision"):
            replay(rev, answer, {**saved, "items": []}, comparisons=False)
