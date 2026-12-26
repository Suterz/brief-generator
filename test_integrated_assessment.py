from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from analysis.integrated_assessment import exact_copy, link_readings, obligations, score
from analysis.integrated_consequences import proposals
from analysis.integrated_pair import measures, replay
from analysis.integrated_report import changes, trace
from analysis.integrated_workload import projection, summary
from briefgen.contracts import canonical, digest, save
from briefgen.reviewer_integrated import decide
from test_integrated_reviewer import action, attach, revision
from test_q8_resolution import LOC, READING


class AssessmentTests(TestCase):
    def sample(self, citation=False):
        brief = revision(citation)
        items = [attach("facts/f2"), attach(LOC)] if citation else [action(replacement=READING)]
        key = {"subject": "scale", "expected": "citation_repair" if citation else "material_correction",
               "category": "citation" if citation else "fact"}
        text = json.dumps({"basis": "Compare the reported reading of 50.", "findings": items, "unresolved": []})
        decision = decide(brief, text, execution=True)
        note = {"identity": "review", "final_sha256": digest(text),
                "science": "correct", "premises": True, "compatible": True,
                "evidence": True, "educational": True, "faithful": True, "preserved": True,
                "basis": "The only cited reading is 50.", "auxiliary_errors": [],
                "actions": [{"location": item["location"], "item_sha256": digest(item),
                             "quality": "sufficient", "harmful": False,
                             "warranted": True, "basis": "Supplies the correct reading."} for item in items]}
        audit = {"final_sha256": digest(text), "execution": True, "contract": "pass"}
        return brief, key, audit, text, decision, note, "review"

    def test_coverage_native_and_prospective(self):
        for citation in (False, True):
            row = score(*self.sample(citation))
            self.assertTrue(row["strict"])
            self.assertEqual(set(row["usable_required"]), row["required"].keys())
        expected = obligations({"topic": "28", "expected": "citation_repair"})
        self.assertEqual(set(expected), {"facts/f4", "steps/1[1]", "terms/2"})
        self.assertTrue(all(item == {"material": False, "sources": ["d5-4-58"]} for item in expected.values()))

    def test_independent_assessments_never_follow_disposition_alone(self):
        for axis in ("premises", "compatible", "evidence", "educational", "faithful", "preserved"):
            sample = self.sample()
            sample[-2][axis] = False
            row = score(*sample)
            self.assertTrue(row["matched"])
            self.assertFalse(row["strict"])
        sample = self.sample()
        sample[-2]["actions"][0].update(quality="insufficient", harmful=True)
        row = score(*sample)
        self.assertTrue(row["science"])
        self.assertFalse(row["repair"])
        self.assertFalse(row["strict"])
        self.assertEqual(row["harmful"], 1)

    def test_inheritance_does_not_earn_credit_for_an_omitted_finding(self):
        brief, key, audit, text, _, notes, identity = self.sample(True)
        data = json.loads(text)
        data["findings"].pop()
        notes["actions"].pop()
        text = json.dumps(data)
        audit.update(final_sha256=digest(text))
        notes.update(final_sha256=digest(text))
        decision = decide(brief, text, execution=True)
        row = score(brief, key, audit, text, decision, notes, identity)
        old = {"required": {loc: {"usable": False} for loc in row["required"]}}
        measured = trace(brief, text, decision, row, old)
        self.assertFalse(row["strict"])
        self.assertTrue(measured["same_assertions"])
        self.assertEqual(measured["counts"]["effects"], 3)
        self.assertEqual(measured["counts"]["citation_required"], 2)
        self.assertEqual(measured["counts"]["original_explicit"], 1)
        self.assertEqual(measured["counts"]["original_usable"], 1)
        self.assertEqual(measured["counts"]["prior_usable"], 0)
        self.assertFalse(measured["required"][LOC]["explicit"])
        decision["candidate"]["authorization_changes"].pop(LOC)
        with self.assertRaisesRegex(ValueError, "reported evidence"):
            changes(brief, decision["candidate"])

    def test_rejected_neighbor_is_retained_but_no_usable_edit_survives(self):
        brief, _, _, text, _, notes, _ = self.sample(True)
        data = json.loads(text)
        data["findings"][1]["add_evidence"][0]["quote"] = "Not the recorded value."
        notes["actions"][1]["quality"] = "insufficient"
        text = json.dumps(data)
        decision = decide(brief, text, execution=True)
        grade = {"harmful": 0, "expected": "citation_repair", "reading": notes,
                 "required": {loc: {"material": False, "sources": ["s2"]} for loc in ("facts/f2", LOC)},
                 "usable_required": []}
        counts = trace(brief, text, decision, grade)["counts"]
        self.assertEqual((counts["retained"], counts["valid"], counts["effects"]), (2, 1, 0))
        self.assertEqual((counts["citation_explicit"], counts["citation_sufficient"], counts["citation_usable"]),
                         (2, 1, 0))

    def test_incomplete_readings_and_stale_finals_are_rejected(self):
        for damage in ("proposal", "response", "identity", "science", "reading", "location"):
            sample = self.sample(True)
            if damage == "proposal":
                sample[-2]["actions"].pop()
            elif damage == "response":
                sample[2]["final_sha256"] = "different"
            elif damage == "identity":
                sample[-2]["identity"] = "different"
            elif damage == "reading":
                sample[-2]["final_sha256"] = "0" * 64
            elif damage == "location":
                sample[-2]["actions"][0]["location"] = "introduction[0]"
            else:
                sample[2]["execution"] = False
            with self.assertRaises(ValueError):
                score(*sample)

    def test_first_readings_are_bound_before_recording_fidelity(self):
        brief, key, audit, text, decision, note, identity = self.sample(True)
        cases = [("review-001", {}, brief, text, decision, audit, identity)]
        original = deepcopy(note)
        del original["identity"], original["faithful"]
        for item in original["actions"]:
            del item["item_sha256"]
        with TemporaryDirectory() as td:
            folder = Path(td)
            path = folder / "review-001.json"
            with self.assertRaisesRegex(ValueError, "record all"):
                link_readings(cases, folder)
            save(path, original)
            linked = link_readings(cases, folder)["review-001"]
            self.assertNotIn("faithful", linked)
            with self.assertRaisesRegex(ValueError, "fidelity"):
                score(brief, key, audit, text, decision, linked, identity)
            self.assertEqual({**linked, "faithful": True}, note)
            self.assertEqual(json.loads(path.read_text()), original)
            for changed in ({"faithful": True}, {"actions": original["actions"][::-1]},
                            {"final_sha256": "0" * 64}, {"actions": []}):
                save(path, {**original, **changed})
                with self.assertRaises(ValueError):
                    link_readings(cases, folder)

    def test_unrelated_revision_change_or_missing_witness_disqualifies(self):
        sample = self.sample(True)
        before, key, _, _, decision, _, _ = sample
        altered = deepcopy(decision)
        packet = altered["candidate"]["packet"]
        packet["complete_brief"]["facts"][0]["scope"] = "Unrelated change."
        altered["candidate"]["revision"] = digest(packet)
        self.assertFalse(exact_copy(before, altered, key))
        decision["items"][0]["witnesses"].clear()
        row = score(*sample)
        self.assertFalse(row["faithful"])
        self.assertFalse(row["strict"])

    def test_parser_replay_preserves_all_comparisons_actions_and_errors(self):
        brief = revision(True)
        comparisons = [{"asserted": READING, "established": "Recorded by s2.", "impact": "Attach the reading."},
                       {"asserted": "Calibrated", "established": "Unknown.", "impact": "The date remains open."}]
        for kind in ("copy", "question", "invalid"):
            items = [attach("facts/f2"), attach(LOC)]
            if kind == "invalid":
                items[0]["grounds"] = ["s2"]
            text = json.dumps({"basis": comparisons, "findings": items,
                               "unresolved": ["Date of calibration?"] if kind == "question" else []})
            saved = decide(brief, text, execution=True, comparisons=True)
            original = deepcopy(saved)
            result = replay(brief, text, saved, comparisons=True)
            self.assertEqual((result["comparisons"], result["questions"]), (2, int(kind == "question")))
            self.assertEqual(original, saved)
            self.assertNotEqual(result["original"], result["text_basis_replay"])
            saved["items"][1]["submitted"]["reason"] = "An altered reason."
            with self.assertRaisesRegex(ValueError, "changed across"):
                replay(brief, text, saved, comparisons=True)
        brief, _, _, text, saved, *_ = self.sample()
        result = replay(brief, text, saved, comparisons=False)
        self.assertEqual(result["original"], result["text_basis_replay"])

    def test_repeated_drafts_do_not_count_as_distinct_corrections(self):
        sample = self.sample()
        grade = score(*sample)
        actions = grade["reading"]["actions"] * 2
        counts = measures(grade, actions, {LOC: {"verified_sufficient": True, "usable": False}})
        self.assertEqual([counts[k] for k in ("proposals", "locations", "sufficient_targets", "usable")],
                         [2, 1, 1, 0])
        counts = measures(grade, actions, {LOC: {"sufficient": False, "usable": False}})
        self.assertEqual((counts["necessary_locations_proposed"], counts["sufficient_targets"]), (1, 0))

    def test_a_valid_but_harmful_edit_can_be_blocked_by_two_independent_problems(self):
        rev = revision(True)
        # The second passage was never authorized at the fact. The incorrect
        # revision at the conclusion only uses authorized references.
        items = [action("facts/f2", grounds=["s2"], replacement="A reading of 50 was recorded."),
                 action(LOC, grounds=["s1"], replacement="The final reading was 75.")]
        original = deepcopy(items)
        for packet, questions, execution in [(False, ["When?"], True), (True, ["When?"], True),
                                              (True, [], True), (True, [], False)]:
            edits = [{k: v for k, v in a.items() if k != "grounds"} for a in items] if packet else items
            final = json.dumps({"basis": "A reading.", "findings": edits, "unresolved": questions})
            saved = decide(rev, final, execution=execution, packet_evidence=packet)
            reading = {"final_sha256": digest(final), "actions": [
                {"location": a["location"], "item_sha256": digest(a), "harmful": a["location"] == LOC,
                 "quality": "unnecessary", "warranted": False} for a in edits]}
            row = proposals(rev, final, saved, reading, packet_evidence=packet)
            self.assertEqual(row["counts"]["harmful_valid"], 1)
            self.assertEqual(row["counts"]["harmful_copied"], int(execution and not questions))
            self.assertEqual(row["counts"]["harmful_extra_if_questions_ignored"], int(execution and bool(questions)))
            if not packet:
                self.assertEqual(row["actions"][0]["outside_access"], ["s2"])
                self.assertEqual(row["actions"][1]["outside_access"], [])
                self.assertEqual(row["without_questions"], "incomplete")
                self.assertEqual(row["without_grounds"], "withhold")
                self.assertEqual(row["also_without_questions"], "material_correction")
            self.assertNotIn("candidate", row)
            self.assertEqual(items, original)
            reading["actions"].reverse()
            with self.assertRaisesRegex(ValueError, "different action"):
                proposals(rev, final, saved, reading, packet_evidence=packet)

    def test_consequences_require_a_matching_text_submission(self):
        rev, _, _, text, saved, reading, _ = self.sample()
        row = proposals(rev, text, saved, reading)
        self.assertEqual((row["counts"]["sufficient_copied"], row["counts"]["unnecessary_copied"]), (1, 0))
        self.assertEqual(row["counts"]["extra_copies_if_questions_ignored"], 0)
        with self.assertRaisesRegex(ValueError, "different submission"):
            proposals(rev, text + " ", saved, reading)
        rev, _, _, text, saved, reading, _ = self.sample(True)
        with self.assertRaisesRegex(ValueError, "evidence change"):
            proposals(rev, text, saved, reading)

    def test_workload_reports_ground_fields_separately_from_scientific_credit(self):
        sample = self.sample()
        brief, _, _, text, decision, *_ = sample
        grade = score(*sample)
        timing = {"final_sha256": digest(text), "execution_verified": True, "reasoning_state": "reported",
                  "prompt_tokens": 200, "generated_tokens": 100, "reasoning_tokens": 30,
                  "prompt_ms": 40, "generation_ms": 500, "wall_seconds": .55}
        row = trace(brief, text, decision, grade)
        measured = summary(grade, row, decision, timing)
        self.assertEqual((measured["strict"], measured["copies"], measured["usable"]), (1, 1, 1))
        fake = SimpleNamespace(encode=lambda s, **_: SimpleNamespace(ids=list(s)))
        sizes = {"bound": 200, "packet": 150}
        estimate = projection(text, sizes, timing, fake)
        # Even an empty grounds field must be generated under the old contract.
        removed = len('"grounds":[],')
        self.assertEqual(estimate, {"ground_ids": 0, "canonical_tokens_removed": removed,
                                    "estimated_prompt_ms_saved": 10, "estimated_output_ms_saved": 5 * removed})
        other = json.loads(text)
        other["findings"][0]["grounds"] = ["s1", "s2"]
        changed = canonical(other).decode()
        with self.assertRaisesRegex(ValueError, "unmatched"):
            projection(changed, sizes, timing, fake)
        updated = projection(changed, sizes, dict(timing, final_sha256=digest(changed)), fake)
        self.assertEqual(updated["ground_ids"], 2)
        self.assertEqual(updated["canonical_tokens_removed"], removed + len('"s1","s2"'))
        with self.assertRaisesRegex(ValueError, "different grade"):
            summary(grade, row, decision, dict(timing, execution_verified=False))

    def test_capped_work_can_contain_a_sufficient_proposal_but_no_copy(self):
        brief, key, audit, text, _, note, identity = self.sample()
        note["science"] = "incomplete"
        decision = decide(brief, text, execution=False)
        grade = score(brief, key, dict(audit, execution=False), text, decision, note, identity)
        row = trace(brief, text, decision, grade)
        timing = {"final_sha256": digest(text), "execution_verified": False, "reasoning_state": "cap-or-near-cap",
                  "prompt_tokens": 200, "generated_tokens": 12345, "reasoning_tokens": 12000,
                  "prompt_ms": 40, "generation_ms": 500, "wall_seconds": .55}
        values = summary(grade, row, decision, timing)
        self.assertEqual((values["sufficient_targets"], values["usable"], values["at_reasoning_limit"]), (1, 0, 1))
        self.assertEqual((values["strict"], values["execution"], values["copies"], values["invalid_actions"]),
                         (0, 0, 0, 0))
