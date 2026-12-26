from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from briefgen import semantic
from briefgen.contracts import digest, read, save, verify_snapshots
from briefgen.protocol import assignment_with_ids
from briefgen.semantic import patch_content, prompt_passage
from briefgen.workflow import Stop, add_passage


class SemanticHandoffTests(unittest.TestCase):
    def test_prompt_keeps_the_whole_context_without_repeating_the_quote(self):
        span = {"quote": "except years divisible by 400", "context": "rule: except years divisible by 400.",
                "start": 12, "end": 41}
        prompt = prompt_passage(span)
        self.assertNotIn("context", prompt)
        self.assertEqual(prompt["before_quote"] + prompt["quote"] + prompt["after_quote"], span["context"])
        self.assertEqual((prompt["start"], prompt["end"]), (span["start"], span["end"]))

    def test_saved_neighbors_belong_to_the_retained_occurrence(self):
        from hashlib import sha256

        text = "Checked. Record one. Checked. Record two."
        quote = "Checked."
        start = text.rindex(quote)
        checksum = sha256(text.encode()).hexdigest()
        source = {"id": "d", "url": "urn:example", "raw_sha256": checksum, "text_sha256": checksum}
        row = {"id": "p", "source_id": "d", "quote": quote, "start": start, "end": start + len(quote),
               "context": text}
        with TemporaryDirectory() as folder:
            store = Path(folder)
            (store / f"{checksum}.raw").write_text(text)
            save(store / "r1-01.json", {"action": "document", "result": {
                "page": source["url"], "sha256": checksum, "text": text}})

            def verify(**changes):
                verify_snapshots({"sources": [source], "passages": [{**row, **changes}]}, store)

            verify()
            verify(context=quote)
            verify(start=float(start))
            actual = prompt_passage(row)
            self.assertEqual(actual["before_quote"], text[:start])
            self.assertEqual(actual["after_quote"], " Record two.")
            for changes in ({"source_id": "other"}, {"context": "Invented. " + quote},
                            {"context": quote + " Record one."}, {"end": len(text) + 5},
                            {"start": start + .25}, {"context": text[:-1] + "!"}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    verify(**changes)

    def test_repeated_quote_in_both_preview_sizes(self):
        quote = "A second reading was taken here."
        text = "Heading. " * 42 + quote + " One. " + quote + " Two."
        start = text.rindex(quote)
        for padding in (90, 180):
            row = {"quote": quote, "start": start, "end": start + len(quote), "context": text[start-padding:]}
            prompt = prompt_passage(row)
            self.assertEqual(prompt["before_quote"], text[start-padding:start])
            self.assertEqual(prompt["after_quote"], " Two.")

        text = "Heading. " * 42 + quote.ljust(90) + quote + " Two."
        start = text.index(quote)
        rows = []
        add_passage(rows, "s", text, start, quote, ["rule"], {"rule": "What was measured?"})
        self.assertEqual(prompt_passage(rows[0])["before_quote"], text[start-90:start])

    def test_opaque_ids_do_not_change_the_assignment(self):
        original = {"clarification": None, "requirements": [{"id": "R1", "question": "What happens?"}],
                    "searches": ["one query", "another query"]}
        assigned = assignment_with_ids(original)
        self.assertEqual(assigned["requirements"], [{"id": "req-1", "question": "What happens?"}])
        original["requirements"].append({"id": "r1", "question": "Where?"})
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            assignment_with_ids(original)

    def test_first_draft_uses_the_current_research_revision(self):
        request = {"material": []}
        assignment = {"requirements": [{"id": "rule", "question": "When can the crate leave?"}]}
        evidence = {"passages": [], "sources": []}
        seen = []

        def draft(name, _skill, packet, _schema, _tokens):
            self.assertEqual(name, "synthesize-01")
            seen.append(packet)
            raise Stop("test", "Captured the input before authoring.")

        with TemporaryDirectory() as folder:
            out = Path(folder)
            for i in (1, 4, 5):
                save(out / f"support-{i:02}.json",
                     {"support_notes": [{"claim": f"Note {i}"}], "open_gaps": [f"Gap {i}"]})
            for i in (1, 4):
                with self.assertRaises(Stop):
                    semantic.run(out, draft, request, assignment, [], research_revision=i,
                                 completed_evidence=evidence)
            self.assertEqual(seen[0]["support_notes"], [{"claim": "Note 1"}])
            self.assertEqual(seen[0]["research_open_gaps"], ["Gap 1"])
            self.assertEqual(seen[1]["support_notes"], [{"claim": "Note 1"}, {"claim": "Note 4"}])
            self.assertEqual(seen[1]["research_open_gaps"], ["Gap 4"])
            self.assertEqual(seen[1]["passages"], [])
            self.assertEqual(seen[1]["unmapped"], ["rule"])

    def test_research_checkpoint_binds_both_attempted_and_resumed_drafts(self):
        with TemporaryDirectory() as folder:
            source = Path(folder)
            request = {"material": [], "question": "When can the crate leave?"}
            assignment = {"requirements": [{"id": "rule", "question": request["question"]}]}
            evidence = {"passages": [], "sources": [], "request_sha256": digest(request),
                        "assignment_sha256": digest(assignment)}
            outcome = {"status": "resource_limit_reached", "reason": "synthesize-01: exhausted",
                       "request_sha256": digest(request)}
            support = {"support_notes": [{"claim": "The check is pending."}],
                       "open_gaps": ["Which crate?"], "disposition": "finish_and_write"}
            save(source / "topic-request.json", request)
            save(source / "job-outcome.json", outcome)
            save(source / "research-assignment.json", assignment)
            save(source / "support-03.json", support)
            save(source / "evidence-03.json", evidence)
            save(source / "synthesize-01.response.json", {"choices": [{"finish_reason": "length"}]})
            attempt = source / "synthesize-01.input.json"
            current = semantic.packet_for(source, request, assignment, evidence, research_revision=3)
            legacy = semantic.packet_for(source, request, assignment, evidence)

            def checkpoint(packet):
                save(attempt, {"packet": packet, "call": {"input_sha256": digest(packet)}})
                return semantic.saved_research(source, digest(request))

            old = checkpoint(legacy)
            save(source / "support-02.json", support)
            self.assertNotEqual(digest(old), digest(checkpoint(legacy)))
            (source / "support-02.json").unlink()
            save(source / "support-03.json", {**support, "open_gaps": ["Another gap"]})
            self.assertNotEqual(digest(old), digest(checkpoint(legacy)))
            save(source / "support-03.json", support)
            save(source / "repair-budget.json", {"limit": 1, "ledger": "unused"})
            self.assertEqual(checkpoint(current)["synthesis_input_sha256"], digest(current))
            for wrong in (legacy, {**current, "request": {}}, {**current, "requirements": []},
                          {**current, "sources": [{"id": "other"}]}, {**current, "support_notes": []}):
                with self.subTest(packet=wrong), self.assertRaises(ValueError):
                    checkpoint(wrong)
            save(attempt, {"packet": current, "call": {"input_sha256": digest(legacy)}})
            with self.assertRaises(ValueError):
                semantic.saved_research(source, digest(request))
            save(source / "job-outcome.json", {**outcome, "request_sha256": digest({})})
            with self.assertRaises(ValueError):
                checkpoint(current)
            save(source / "job-outcome.json", {k: v for k, v in outcome.items() if k != "request_sha256"})
            with self.assertRaises(ValueError):
                checkpoint(current)

    def test_research_copy_allows_later_rounds_and_blocks_changed_history(self):
        with TemporaryDirectory() as folder:
            source, out = Path(folder) / "source", Path(folder) / "repair"
            source.mkdir()
            out.mkdir()
            store = source / "retrieval"
            store.mkdir()
            save(store / "r1-01.json", {"action": "web-search", "result": {"admitted": [{"title": "Record"}]}})
            save(source / "support-02.json", {"support_notes": [], "open_gaps": ["Dispatch date"]})
            save(out / "support-03.json", {"support_notes": [], "open_gaps": []})
            pin = semantic.research_history(source)
            semantic.copy_research(source, out, pin)
            self.assertEqual(read(out / "support-03.json")["open_gaps"], [])
            self.assertEqual(read(out / "support-02.json")["open_gaps"], ["Dispatch date"])
            save(out / "support-01.json", {"support_notes": [], "open_gaps": ["Wrong job"]})
            with self.assertRaisesRegex(ValueError, "research history"):
                semantic.copy_research(source, out, pin)
            (out / "support-01.json").unlink()
            save(store / "r1-01.json", {"action": "web-search", "result": {"admitted": [{"title": "Other"}]}})
            with self.assertRaisesRegex(ValueError, "research history"):
                semantic.copy_research(source, out, pin)
            updated = semantic.research_history(source)
            save(source / "support-02.json", {"support_notes": [], "open_gaps": []})
            with self.assertRaisesRegex(ValueError, "research history"):
                semantic.research_history(source, updated)

    def test_interrupted_browser_binds_saved_leads_and_available_documents(self):
        with TemporaryDirectory() as folder:
            source = Path(folder)
            store = source / "retrieval"
            store.mkdir()
            request = {"question": "What arrived?"}
            save(source / "topic-request.json", request)
            save(source / "job-outcome.json", {"status": "interrupted", "request_sha256": digest(request)})
            save(source / "research-assignment.json", {"requirements": []})
            save(source / "research-interruption-01.json", {"reason": "interrupted"})
            save(store / "r1-01.json", {"action": "web-search", "result": {"admitted": [{"title": "Record"}]}})

            def checkpoint():
                return digest(semantic.saved_research(source, digest(request)))

            before = checkpoint()
            save(store / "r1-01.json", {"action": "web-search", "result": {"admitted": [{"title": "Other"}]}})
            self.assertNotEqual(before, checkpoint())
            save(store / "r1-02.json", {"action": "document", "result": {"sha256": digest("document")}})
            without_raw = checkpoint()
            (store / f"{digest('document')}.raw").write_text('"document"')
            self.assertNotEqual(without_raw, checkpoint())

    def test_targeted_patch_does_not_rebuild_the_example_or_calculations(self):
        brief = {"steps": [{"explanation": "Incorrect", "id": "step-1"}],
                 "example": {"result": "65 knots"},
                 "derivations": [{"expression": "50 + 10 + 5", "result": "65"}]}
        before = deepcopy(brief)
        patch = {"/steps/0/explanation": "Corrected"}
        revised = patch_content(lambda *_: patch, brief, {}, {"fields": list(patch)}, [], 1)
        self.assertEqual(brief, before)
        self.assertEqual(revised["derivations"], before["derivations"])
        self.assertEqual(revised["example"], before["example"])
        self.assertEqual(revised["steps"][0]["explanation"], "Corrected")

    def test_reconsider_cannot_bypass_an_exact_check_even_with_a_literal_witness(self):
        brief = {"revision": 1, "content": {"derivations": [{"result": "90"}]}}
        evidence = {"passages": [], "sources": []}
        plan = {"action": "reconsider", "reason": "The number is rounded.", "fields": [],
                "witnesses": [{"path": "/derivations/0/result", "quote": "90"}]}

        def call(name, _skill, packet, _schema, _tokens):
            if name.endswith("-01"):
                return plan
            self.assertIn("2960/33", packet["prior_repairs"][-1]["protocol_error"])
            return {**plan, "action": "no_progress"}

        with TemporaryDirectory() as folder, patch.object(semantic, "check_brief",
                side_effect=ValueError("reported result disagrees; exact value is 2960/33")), \
                patch.object(semantic, "review") as reviewer:
            with self.assertRaises(Stop) as stopped:
                semantic.run(Path(folder), call, {}, {"requirements": []}, [],
                             previous={"brief": brief, "evidence": evidence})
            self.assertEqual(stopped.exception.status, "repeated_failure_without_progress")
            reviewer.assert_not_called()
            rendered = read(Path(folder) / "reconsideration-rejected-01.json")
            self.assertIn("2960/33", rendered["protocol_error"])

    def test_unchanged_brief_and_witness_do_not_repeat_the_same_review(self):
        brief = {"revision": 1, "content": {"conclusion": {"explanation": "The evidence leaves a gap."}}}
        evidence = {"passages": [], "sources": []}
        plan = {"action": "reconsider", "reason": "The gap is acknowledged.", "fields": [],
                "witnesses": [{"path": "/conclusion/explanation", "quote": "The evidence leaves a gap."}]}
        findings = [{"kind": "missing_evidence", "observation": "The requested relationship is still unsupported."}]

        def call(name, _skill, packet, _schema, _tokens):
            if name.endswith(("-01", "-02")):
                return plan
            self.assertIn("already declined", packet["prior_repairs"][-1]["protocol_error"])
            return {**plan, "action": "no_progress"}

        with TemporaryDirectory() as folder, patch.object(semantic, "check_brief"), \
                patch.object(semantic, "review", return_value=findings) as reviewer:
            with self.assertRaises(Stop):
                semantic.run(Path(folder), call, {}, {"requirements": []}, [],
                             previous={"brief": brief, "evidence": evidence})
            self.assertEqual(reviewer.call_count, 2)
