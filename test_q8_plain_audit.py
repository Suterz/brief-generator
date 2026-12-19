from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest, save
from scripts.research_q8_audit import check_sequence
from scripts.research_q8_plain import proof_gaps
from scripts.research_q8_plain_audit import (
    CASES, FIDELITY, REVERSE, SCOPES, TARGETS, evaluate, extraction_record, fidelity_grade, inventory_difference,
)
from scripts.research_q8_plain_screen import verified_prior
from test_q8_plain import A_EDIT, F_EDIT, GROUNDED, RESULT, TARGET, WITNESS, packet


def verified(observation):
    if observation["kind"] != "material":
        return {"verified": True, "findings": []}
    findings = [{"kind": "material_correction", "source": observation.get("source", "-"),
                 "location": observation["location"], "replacement_options": observation["replacements"]}]
    return {"verified": True, "findings": findings}


def fixture(remaining):
    roles = tuple(SCOPES) if remaining else ("applications",)
    science, previous, extracts, grades, audits = {}, {}, {}, {}, {}
    for case in CASES:
        key = case.replace("/", ".")
        observations = []
        for role in roles:
            row = {"role": role, "kind": "clear"}
            if (role == "applications" and case in TARGETS) or (role == "recorded_facts" and case == CASES[3]):
                row.update(kind="material", location=TARGETS[case],
                           replacements=[F_EDIT if role == "recorded_facts" else A_EDIT])
                if role == "recorded_facts":
                    row.update(source="s1", source_quote=WITNESS)
            grades_for_phase = previous if remaining and role == "applications" else science
            grades_for_phase[f"{key}.{role}"] = {**GROUNDED, "science": "correct", "observations": [row],
                                               "repair": "sufficient" if "replacements" in row else "none"}
            observations.append(row)
        for reverse in ([False, True] if remaining and case in REVERSE else [False]):
            label = key + (".reverse" if reverse else ".extract")
            audits[label] = {"execution": True, "contract": "pass", "response_sha256": label}
            grades[label] = {**{field: True for field in FIDELITY}, "response_sha256": label,
                             "basis": "Compared with the original passages.", "faithful": True}
            ordered = observations[::-1] if reverse else observations
            tasks = {row["role"]: verified(row) for row in ordered}
            extracts[label] = {"transcript": deepcopy(ordered)}
            if remaining:
                extracts[label]["candidate"] = {"tasks": tasks,
                                                  "disposition": "material_correction" if case in TARGETS else "accept"}
            else:
                extracts[label]["tasks"] = tasks
    study = {"extractions": extracts, "phase": "remaining" if remaining else "applications",
             "audits": audits, "science": science, "previous_science": previous, "extraction_sha256": "frozen",
             "proof_gaps": {label: [] for label in {**science, **previous}}}
    return study, {"reviews": grades, "grader": "reader", "study_sha256": digest(study), "extraction_sha256": "frozen"}


class IndependentTranscriptionTests(TestCase):
    def test_a_faithful_index_of_a_partial_review_is_still_incomplete(self):
        full = f"See **{RESULT}**: “{TARGET}”\n\nCompare `example/scenario[0]`."
        self.assertEqual(proof_gaps(packet(), "applications", full), [])
        self.assertEqual(proof_gaps(packet(), "bindings", "See introduction[0] and conclusion[0]."), [])
        for final in ("No error.", full.replace(TARGET, "A shortened statement."),
                      full.replace(RESULT, "example/result[01]"), full.replace("example/scenario[0]", RESULT)):
            gaps = proof_gaps(packet(), "applications", final)
            self.assertTrue(gaps)
            for remaining in (False, True):
                study, grades = fixture(remaining)
                study["proof_gaps"]["fresh.dev-03.applications"] = gaps
                scores = evaluate(study, {**grades, "study_sha256": digest(study)})
                outcome = scores["extractions"]["fresh.dev-03.extract"]
                self.assertTrue(outcome["faithful"] and outcome["mapped"])
                self.assertEqual(outcome["proof_gaps"], {"applications": gaps})
                self.assertFalse(outcome["validated"] or scores["screen_passed"])
        del study["proof_gaps"]["fresh.dev-03.applications"]
        with self.assertRaisesRegex(ValueError, "coverage"):
            evaluate(study, {**grades, "study_sha256": digest(study)})

    def test_exact_transcription_can_fail_on_the_scientific_packet(self):
        finals = {"applications": f"Error at {RESULT}. The sentence differs. {A_EDIT}"}
        row = {"kind": "material", "passages": ["A01"], "location": RESULT, "replacements": [A_EDIT]}
        status = {"scorable": True, "status": "complete"}
        result = extraction_record(status, json.dumps({"observations": [row]}), finals, packet(), "original")
        self.assertEqual(result["transcript"][0]["text"], finals["applications"])
        self.assertIn("exact target", result["validation_error"])
        self.assertNotIn("transcription_error", result)
        finals["applications"] = f"{RESULT}: {TARGET} Proposed: {A_EDIT}"
        result = extraction_record(status, json.dumps({"observations": [row]}), finals, packet(), "original")
        self.assertTrue(result["tasks"]["applications"]["verified"])
        result = extraction_record(status, "{}", finals, packet(), "invalid")
        self.assertIn("transcription_error", result)
        self.assertNotIn("tasks", result)

    def test_matching_passages_cannot_hide_reclassification_or_a_lost_replacement(self):
        item = {"kind": "material", "location": RESULT, "passages": ["A01", "A02"], "replacements": [A_EDIT]}
        original = {"applications": {"observations": [item]}}
        actual = {**item, "role": "applications"}
        self.assertFalse(inventory_difference(original, [actual]))
        for change in ({"kind": "context"}, {"location": "example/limits[0]"}, {"replacements": []},
                       {"role": "explanations"}, {"replacements": [F_EDIT]}):
            self.assertTrue(inventory_difference(original, [{**actual, **change}]))

    def test_faithful_error_cannot_advance_and_correct_science_cannot_mask_reference_loss(self):
        study, grades = fixture(False)
        self.assertTrue(evaluate(study, grades)["screen_passed"])
        label = "history.brief-07.applications"
        study["science"][label]["science"] = "incorrect"
        with self.assertRaisesRegex(ValueError, "exact study"):
            evaluate(study, grades)
        failed = evaluate(study, {**grades, "study_sha256": digest(study)})
        self.assertFalse(failed["screen_passed"])
        self.assertTrue(all(item["faithful"] for item in failed["extractions"].values()))
        study["science"][label]["science"] = "correct"
        value = grades["reviews"]["history.brief-07.extract"]
        value["references"] = False
        with self.assertRaisesRegex(ValueError, "contradictory"):
            evaluate(study, grades)
        value["faithful"] = False
        self.assertFalse(evaluate(study, grades)["screen_passed"])
        with self.assertRaisesRegex(ValueError, "unbound"):
            fidelity_grade(value, "different")

    def test_reverse_order_preserves_individual_proposals_and_clearances(self):
        study, grades = fixture(True)
        result = evaluate(study, grades)
        self.assertTrue(result["screen_passed"])
        self.assertEqual(result["order_stable"], {case: True for case in REVERSE})
        label = "fresh.dev-07.reverse"
        del study["extractions"][label]["candidate"]["tasks"]["recorded_facts"]
        study["extractions"][label]["transcript"].pop()
        changed = evaluate(study, {**grades, "study_sha256": digest(study)})
        self.assertFalse(changed["screen_passed"])
        self.assertFalse(changed["order_stable"]["fresh/dev-07"])
        self.assertTrue(changed["extractions"][label]["inventory_difference"])

    def test_faithful_extraction_cannot_supply_grounding_for_a_correct_conclusion(self):
        for field, value in GROUNDED.items():
            study, grades = fixture(False)
            study["science"]["history.brief-07.applications"][field] = not value
            result = evaluate(study, {**grades, "study_sha256": digest(study)})
            self.assertEqual((result["science_correct"], result["grounded"]), (4, 3))
            self.assertTrue(all(r["faithful"] and r["validated"] for r in result["extractions"].values()))
            self.assertFalse(result["screen_passed"])

    def test_extension_requires_replay_and_the_same_grade_on_both_copies(self):
        study, grades = fixture(False)
        study["records"] = {"first": "original"}
        with TemporaryDirectory() as tmp, patch("scripts.research_q8_plain_audit.inspect", return_value=study), \
                patch("scripts.research_q8_selection.station_tokenizer"), \
                patch("scripts.research_q8_plain_screen.prior_science", return_value=study["records"]):
            archive = Path(tmp)
            panel = archive / "q8-1214-c-unit/panel"
            report = archive / "reports-1214" / panel.parent.name
            panel.mkdir(parents=True)
            report.mkdir(parents=True)

            def assess():
                grades["study_sha256"] = digest(study)
                save(panel / "extraction-grades.json", grades)
                save(report / "study.json", study)
                save(report / "extraction-grades.json", grades)
                save(report / "scores.json", evaluate(study, grades))

            assess()
            self.assertEqual(verified_prior(panel, archive), study["records"])
            save(panel / "extraction-grades.json", {**grades, "grader": "different"})
            with self.assertRaisesRegex(ValueError, "independently pass"):
                verified_prior(panel, archive)
            study["extractions"]["fresh.dev-07.extract"]["transcript"][0]["replacements"] = []
            assess()
            with self.assertRaisesRegex(ValueError, "independently pass"):
                verified_prior(panel, archive)

    def test_session_rejects_extra_or_repeated_raw_generations(self):
        calls = {name: {"raw_id": name, "verification_sha256": "v", "request_sha256": "i", "response_sha256": name}
                 for name in ("first", "second")}
        metrics = {"requests": {name: {"request_sha256": "i", "started": i + 2, "ended": i + 3,
                   "artifacts": {".response.json": name, ".verification.json": "v"}} for i, name in enumerate(calls)}}
        self.assertEqual(check_sequence(metrics, calls), set(calls))
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            check_sequence(metrics, {"first": calls["first"]})
        with self.assertRaisesRegex(ValueError, "overlapping"):
            check_sequence(metrics, dict(reversed(calls.items())))
        calls["second"]["raw_id"] = "first"
        with self.assertRaisesRegex(ValueError, "completion identity"):
            check_sequence(metrics, calls)
