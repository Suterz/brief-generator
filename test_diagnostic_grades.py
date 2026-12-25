"""Offline reader tests with an invented scale record. No inference or original cases."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis.diagnostic_grades import assemble, compare_writer, identity, store
from briefgen.contracts import digest
from scripts import research_q8_direct as direct
from scripts.research_q8_resolution import citation_copy, resolve
from scripts.research_q8_scoring import unused_drafts
from test_q8_direct import CLAIM, CLEAR
from test_q8_resolution import COMPLETE, LOC, READING, fixture


def observation():
    return {"science": "correct", "basis": "The scale log records 50.", "premises": True,
            "evidence": True, "compatible": True, "faithful": True, "auxiliary_errors": []}


def proposal(loc, source):
    return {"location": loc, "source": source, "quality": "sufficient", "basis": "Matches the log.",
            "warranted": True, "harmful": False}


def example(*, citation=False, competing=False, bad_quote=False, clear=False, conflict=False, prose_only=False,
            extra_facts=()):
    user = fixture(citation)[0]
    jobs, roles = direct.jobs_for({"sample": user})
    answers = {r: CLEAR for r in roles["sample"]}
    if citation:
        answers["bindings"] = {**CLEAR, "findings": [
            {"location": loc, "source": "s2", "source_quote": READING, "reason": "The log is missing."}
            for loc in ((LOC,) if prose_only else (LOC, "facts/f2"))]}
        if conflict:
            answers["explanations"] = {**CLEAR, "findings": [
                {"location": LOC, "replacement": READING, "source": "s2", "reason": "The citation is missing."}]}
    elif not clear:
        item = {**CLAIM, "source_quote": "Not in the log."} if bad_quote else CLAIM
        answers["recorded_facts"] = {**CLEAR, "findings": [item, *extra_facts]}
        if competing:
            answers["explanations"] = {**CLEAR, "findings": [
                {"location": LOC, "replacement": "It read 50.", "source": "s1", "reason": "The reading is wrong."}]}
    calls, tasks, raw, writers = {}, {}, {}, {}
    for role, value in answers.items():
        text = json.dumps(value)
        calls[role] = {"final": text, "response_sha256": digest(value), "execution": True, "contract": "pass"}
        tasks[role] = direct.parse(jobs[f"sample.{role}"], role, COMPLETE, text)
        raw[role] = {**observation(), "submitted": "findings" if value["findings"] else "clear",
                     "findings": [proposal(f["location"], f["source"]) for f in value["findings"]]}

    def write(label, *_):
        text = json.dumps({"action": "edit", "replacement": READING, "justification": "See the scale."})
        calls[label] = {"final": text, "response_sha256": digest(text), "execution": True, "contract": "pass"}
        writers[label] = {**observation(), **proposal(LOC, None), "response_sha256": digest(text)}
        return COMPLETE, text

    result = resolve(user, tasks, direct.ARM, write, write_single=False)
    if conflict:
        raw["explanations"].update(science="incorrect", evidence=False)
        raw["explanations"]["findings"][0].update(quality="unnecessary", warranted=False)
    elif citation:
        try:
            result["citation_copy"] = citation_copy(user, result)
        except ValueError as error:
            if not prose_only:
                raise
            result["citation_error"] = str(error)
    record = {"case": "sample", "roles": list(tasks), "user_sha256": digest(user), "calls": calls, "result": result}
    record["unused_drafts"] = unused_drafts(record)
    note = {"primary_sha256": identity(digest(user), tasks, calls), "roles": raw, "writers": writers,
            "educational": True, "basis": "The learner can identify the reported reading."}
    users = {"sample": user}
    key = {"sample": {"subject": "scale", "category": "citation" if citation else "fact",
                      "expected": "citation_repair" if citation else "material_correction"}}
    config = {"protocol": "DirectDiagnostic/1", "arm": direct.ARM, "roles": roles, "stage": "matched",
              "suite": "sample", "case_order": list(users), "citation_rereview": False,
              "messages_sha256": digest(users), "key_sha256": digest(key)}
    return {"config": config, "run": "synthetic", "records": {"sample": record}}, users, key, {"sample": note}


class ReadingTests(TestCase):
    def assemble(self, data):
        counts = (0, 0, 1, 3) if data[2]["sample"]["category"] == "citation" else (0, 1, 0, 3)
        with patch.dict("scripts.research_q8_scoring.COUNTS", {"sample": counts}):
            grades, scores = assemble(*data)
        self.assertNotIn("clean", scores)
        self.assertEqual(scores["qualification_credit"], 0)
        return grades["reviews"]["sample"], scores["outcomes"]["sample"]

    def test_primary_and_copy_have_their_own_science_and_fidelity_obligations(self):
        for data in (example(), example(citation=True)):
            grade, outcome = self.assemble(data)
            self.assertTrue(outcome["strict"])
            self.assertTrue(all(r["fields"]["exact"] for r in grade["roles"].values()))
            data[3]["sample"]["roles"]["bindings"]["faithful"] = False
            _, outcome = self.assemble(data)
            self.assertTrue(outcome["science"])
            self.assertFalse(outcome["faithful"] or outcome["strict"])
        data = example(citation=True)
        data[0]["config"]["citation_rereview"] = True
        self.assertFalse(self.assemble(data)[1]["strict"])
        data[0]["records"]["citation-sample"] = deepcopy(data[0]["records"]["sample"])
        with self.assertRaisesRegex(ValueError, "isolated"):
            self.assemble(data)

    def test_bad_witness_keeps_submitted_finding_and_excluded_draft(self):
        data = example(bad_quote=True)
        grade, outcome = self.assemble(data)
        fields = grade["roles"]["recorded_facts"]["fields"]
        self.assertTrue(fields["retained"])
        self.assertFalse(fields["exact"] or outcome["faithful"] or outcome["strict"])
        self.assertIsNone(fields["witnesses"][0]["offsets"])
        self.assertEqual(outcome["unused_drafts"][0]["text"], READING)
        data[3]["sample"]["roles"]["recorded_facts"]["findings"] = []
        with self.assertRaisesRegex(ValueError, "excluded"):
            self.assemble(data)

    def test_competition_needs_a_separate_writer_reading_and_exact_response(self):
        data = example(competing=True)
        grade, outcome = self.assemble(data)
        self.assertTrue(outcome["strict"])
        self.assertEqual(grade["edits"][LOC]["drafts"], ["sufficient", "sufficient"])
        self.assertTrue(grade["writers"]["repair-01"]["fields"]["exact"])
        edit = data[0]["records"]["sample"]["result"]["edits"][LOC]
        edit["reason"] = "An unrelated reason."
        grade, outcome = self.assemble(data)
        self.assertFalse(grade["writers"]["repair-01"]["fields"]["exact"])
        self.assertFalse(outcome["faithful"] or outcome["strict"])
        data[3]["sample"]["writers"]["repair-01"]["response_sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "writer assessment"):
            self.assemble(data)
        data[3]["sample"]["writers"].clear()
        with self.assertRaisesRegex(ValueError, "follow-up"):
            self.assemble(data)

    def test_writer_withhold_preserves_reason_and_target(self):
        raw = {"action": "withhold", "justification": "The unit is unclear."}
        call = {"execution": True, "contract": "pass", "final": json.dumps(raw)}
        edit = {"label": "repair-01", "location": LOC, "method": "writer", "verified": True,
                "binding_additions": [], "withhold": raw["justification"]}
        self.assertTrue(compare_writer(call, edit, LOC)["exact"])
        self.assertFalse(compare_writer(call, edit, "facts/f2")["exact"])
        self.assertFalse(compare_writer({**call, "final": "{"}, edit, LOC)["exact"])
        self.assertFalse(compare_writer({**call, "execution": False}, edit, LOC)["exact"])

    def test_faithful_scientific_error_and_publication_guards(self):
        data = example(clear=True)
        note = data[3]["sample"]
        note["roles"]["recorded_facts"].update(science="incorrect", evidence=False, basis="Misses 25 versus 50.")
        note.update(educational=False, basis="The reported reading is still wrong.")
        _, row = self.assemble(data)
        self.assertTrue(row["faithful"] and row["execution"])
        self.assertFalse(row["science"] or row["educational"] or row["grounded"] or row["strict"])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "scores.json"
            store(path, row, True)
            store(path, row, False)
            with self.assertRaisesRegex(ValueError, "differs"):
                store(path, {**row, "strict": True}, True)
        note["primary_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "different responses"):
            self.assemble(data)
