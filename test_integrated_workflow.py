from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from analysis.integrated_layout import recover
from briefgen import semantic, story_intake
from briefgen.contracts import digest, read, save
from briefgen.repair_budget import ENVIRONMENT_KEY, bind_budget, claim, ticket_history, verify_budget
from briefgen.review_bundle import bind, evaluate, read_packet_trial
from briefgen.reviewer_integrated import PACKET, messages
from briefgen.workflow import prepare, Stop
from scripts import research_integrated_workflow as workflow
from scripts.research_benchmark import make_bundle
from scripts.research_integrated_workflow import trial
from scripts.research_q8_capture import capture, expected_text
from scripts.research_q8_diagnostic_ledger import first_write
from test_integrated_reviewer import action, attach
from test_q8_resolution import LOC, READING


def final(*items):
    return json.dumps({"basis": "The scale was checked and its reading was 50.",
                       "findings": list(items), "unresolved": []})


def replay(*finals):
    answers = iter(finals)

    def invoke(label, messages, schema, token):
        return {"token": token, "id": label, "final": next(answers), "execution": True}
    return invoke


class WorkflowTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        data = ("scale", "citation", "Which reading was recorded?", "The scale was checked.",
                READING, READING, "Independent record.")
        self.bundle = make_bundle(self.root / "original", data, False)
        self.hash = digest(self.bundle)
        self.store = self.root / "original/retrieval"
        self.out = self.root / "trial"
        self.ledger = self.root / "shared.sqlite3"
        env = patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "3"})
        env.start()
        os.environ.pop(ENVIRONMENT_KEY, None)
        self.addCleanup(env.stop)

    def test_citation_only_copy_and_fresh_bound_review(self):
        def invoke(label, inputs, schema, token):
            reviewed = json.loads(inputs[1]["content"])
            bound = "s2" in reviewed["citation_map"]["facts/f2"]["direct"]
            self.assertEqual(bound, label == "review-02")
            self.assertEqual(reviewed["complete_brief"]["conclusion"]["explanation"], READING)
            answer = final() if bound else final(attach("facts/f2"), attach(LOC))
            return {"id": label, "execution": True, "final": answer, "token": token}
        result = trial(self.bundle, self.store, self.out, invoke, ledger=self.ledger)
        self.assertEqual(result["status"], "accept")
        self.assertFalse(result["release"])
        self.assertEqual([r.get("ticket") for r in result["history"]], [1, None])
        changed = read(self.out / "review-02/bundle.json")
        self.assertEqual(changed["schema_version"], "BriefBundle/1")
        self.assertEqual(changed["brief"]["revision"], self.bundle["brief"]["revision"] + 1)
        self.assertEqual(digest(changed), result["accepted_sha256"])
        self.assertEqual(digest(self.bundle), self.hash)
        self.assertEqual(changed["evidence"], self.bundle["evidence"])
        self.assertEqual(read(self.out / "review-01/candidate.json"), changed)
        self.assertNotEqual(result["history"][0]["token"], result["history"][1]["token"])
        self.assertFalse((self.out / "review-01/explanation.md").exists())
        self.assertIn("f2 → s1, s2", (self.out / "review-02/explanation.md").read_text())

    def test_comparison_format_and_statement_sources_survive_fresh_review(self):
        def invoke(label, inputs, schema, token):
            self.assertEqual(schema["properties"]["basis"]["type"], "array")
            packet = json.loads(inputs[1]["content"])
            direct = packet["citation_map"][LOC]["direct"]
            self.assertEqual(packet["citation_map"]["facts/f2"]["direct"], ["s1"])
            self.assertEqual("s2" in direct, label == "review-02")
            findings = [attach(LOC)] if "s2" not in direct else []
            row = {"asserted": READING, "established": READING, "impact": "The record gives the reading."}
            text = json.dumps({"basis": [row], "findings": findings, "unresolved": []})
            return {"id": label, "execution": True, "final": text, "token": token}

        # Only the conclusion states the reading in this fixture.
        self.bundle["brief"]["content"]["facts"][1]["proposition"] = "The scale was checked."
        result = trial(self.bundle, self.store, self.out, invoke, ledger=self.ledger, comparisons=True)
        self.assertEqual(result["status"], "accept")
        self.assertFalse(result["release"])
        explanation = (self.out / "review-02/explanation.md").read_text()
        self.assertIn(f"`{LOC}`: {READING} — `s2`", explanation)
        self.assertNotIn("f2 → s1, s2", explanation)
        self.assertEqual(len(result["history"]), 2)

    def test_local_evidence_survives_persistence_without_widening_authority(self):
        decision, copy = evaluate(self.bundle, self.store, self.hash, final(attach(LOC)), execution=True)
        self.assertEqual(decision["decision"], "citation_repair")
        self.assertEqual(copy["schema_version"], "BriefBundle/2")
        path = self.root / "saved.json"
        save(path, copy)
        loaded = bind(read(path), self.store)
        self.assertEqual(loaded.revision, decision["candidate"]["revision"])
        self.assertEqual(loaded.content, self.bundle["brief"]["content"])
        self.assertEqual(loaded.authorized(LOC), {"s1", "s2"})
        self.assertEqual(loaded.authorized("facts/f2"), {"s1"})
        claims = loaded.local_claims()
        self.assertEqual(claims, {LOC: {"text": READING, "added_sources": ["s2"],
                                       "target_sha256": loaded.targets[LOC].identity(LOC),
                                       "direct": ["s1", "s2"], "via_declared_prerequisites": [],
                                       "checked_arithmetic": []}})
        claims[LOC]["added_sources"].append("s1")
        claims[LOC]["direct"].clear()
        self.assertEqual(loaded.local_claims()[LOC]["added_sources"], ["s2"])
        self.assertEqual(loaded.authorized(LOC), {"s1", "s2"})
        self.assertEqual(bind(self.bundle, self.store).local_claims(), {})
        bad, no_copy = evaluate(copy, self.store, digest(copy),
                                final(action(replacement="A reading was taken. It was 50.")), execution=True)
        self.assertEqual(bad["decision"], "incomplete")
        self.assertIsNone(no_copy)
        copy["brief"]["revision"] += 1
        with self.assertRaisesRegex(ValueError, "different brief"):
            bind(copy, self.store)

    def test_lesson_first_keeps_local_citations_bound_during_fresh_review(self):
        self.bundle["brief"]["content"]["facts"][1]["proposition"] = "The scale was checked."

        def invoke(label, inputs, schema, token):
            restored = recover(inputs[1])
            current = bind(read(self.out / label / "bundle.json"), self.store)
            self.assertEqual(restored.revision, current.revision)
            self.assertEqual(restored.authorized("facts/f2"), {"s1"})
            self.assertEqual(set(restored.local), {LOC} if label == "review-02" else set())
            answer = final(attach(LOC)) if label == "review-01" else final()
            return {"token": token, "id": label, "final": answer, "execution": True}

        result = trial(self.bundle, self.store, self.out, invoke, ledger=self.ledger, lesson_first=True)
        self.assertEqual(result["status"], "accept")
        self.assertEqual([r.get("ticket") for r in result["history"]], [1, None])
        self.assertFalse(result["release"])

    def test_damaged_claim_links_are_rejected_before_export(self):
        _, copy = evaluate(self.bundle, self.store, self.hash, final(attach(LOC)), execution=True)
        original = copy["claim_citations"]["records"][LOC]
        for entry in (None, [], {}, {**original, "alias": "s3"}, {**original, "sources": ["s1"]},
                      {**original, "sources": ["s2", "s2"]}, {**original, "sources": [["s2"]]},
                      {**original, "sources": "s2"}, {**original, "target_sha256": "0" * 64}):
            copy["claim_citations"]["records"][LOC] = entry
            with self.assertRaisesRegex(ValueError, "invalid local evidence"):
                bind(copy, self.store)
        copy["claim_citations"]["records"][LOC] = original
        v = bind(copy, self.store)
        v.local[LOC]["sources"].clear()
        with self.assertRaisesRegex(ValueError, "stale"):
            v.local_claims()
        copy["claim_citations"] = None
        with self.assertRaisesRegex(ValueError, "different brief"):
            bind(copy, self.store)

    def test_revision_and_snapshot_authentication(self):
        for field in ("revision", "assignment"):
            copy = deepcopy(self.bundle)
            if field == "revision":
                copy["brief"]["revision"] += 1
            else:
                copy["assignment"]["searches"][0] = "changed"
            with self.assertRaisesRegex(ValueError, "stale"):
                evaluate(copy, self.store, self.hash, final(), execution=True)
        next(self.store.glob("*.raw")).write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "snapshot"):
            evaluate(self.bundle, self.store, self.hash, final(), execution=True)

    def test_invalid_plan_stops_packet_before_review(self):
        for kind, failure in (("fact", "unknown research question"), ("passage", "unknown research question"),
                              ("duplicate", "duplicate artifact IDs"), ("pending", "clarification")):
            with self.subTest(kind=kind):
                bundle = deepcopy(self.bundle)
                plan, pack = bundle["assignment"], bundle["evidence"]
                if kind == "pending":
                    plan["clarification"] = "Which scale?"
                elif kind == "duplicate":
                    plan["requirements"].append({**plan["requirements"][0], "question": "Who read the scale?"})
                else:
                    rows = pack["passages"] if kind == "passage" else bundle["brief"]["content"]["facts"]
                    rows[0]["requirements"] = ["unknown"]
                pack["assignment_sha256"] = digest(plan)
                bundle["brief"]["evidence_sha256"] = digest(pack)
                out = self.root / kind
                with self.assertRaisesRegex(ValueError, failure):
                    trial(bundle, self.store, out, lambda *_: self.fail("unexpected review"), packet_evidence=True)
                self.assertFalse((out / "review-01").exists())
                self.assertFalse((out / "bundle.json").exists())

    def test_optional_question_and_empty_hints_preserve_the_records(self):
        plan = self.bundle["assignment"]
        plan["requirements"].append({"id": "extra", "question": "Who read the scale?"})
        self.bundle["evidence"]["assignment_sha256"] = digest(plan)
        self.bundle["brief"]["evidence_sha256"] = digest(self.bundle["evidence"])
        for fact in self.bundle["brief"]["content"]["facts"]:
            fact["evidence_ids"] = []

        def invoke(label, inputs, schema, token):
            user = json.loads(inputs[1]["content"])
            self.assertEqual(plan, user["assignment"])
            self.assertEqual(user["retained_excerpts"][1]["quote"], READING)
            self.assertFalse(any(row["evidence_ids"] for row in user["complete_brief"]["facts"]))
            return replay(final())(label, inputs, schema, token)

        result = trial(self.bundle, self.store, self.out, invoke, packet_evidence=True)
        self.assertEqual(result["status"], "accept")
        self.assertFalse(result["repair_history"])
        copy, _ = read_packet_trial(read(self.out / "bundle.json"), self.out)
        self.assertEqual(copy, self.bundle)
        self.assertIn(READING, (self.out / "explanation.md").read_text())

    def web_record(self):
        source = self.bundle["evidence"]["sources"][-1]
        receipt = self.store / f"r1-{source['id']}.json"
        document = read(receipt)
        source.update(url="https://archive.example/scale", publisher="School archive", retrieved_at="2026-12-03")
        document["result"].update(page=source["url"], publisher=source["publisher"], retrieved=source["retrieved_at"])
        save(receipt, document)
        self.bundle["brief"]["evidence_sha256"] = digest(self.bundle["evidence"])
        return source, receipt, document

    def test_altered_publisher_or_date_blocks_review_and_story_intake(self):
        source, _, _ = self.web_record()
        for field, value in (("publisher", "Other archive"), ("retrieved_at", "2000-01-01")):
            altered = deepcopy(self.bundle)
            altered["evidence"]["sources"][-1][field] = value
            altered["brief"]["evidence_sha256"] = digest(altered["evidence"])
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "publisher or retrieval date"):
                trial(altered, self.store, self.root / field, self.fail, packet_evidence=True)
            self.assertFalse((self.root / field / "bundle.json").exists())
            save(self.store.parent / "bundle.json", altered)
            with patch.object(sys, "argv", ["story_intake", str(self.store.parent / "bundle.json"),
                                           "--out", str(self.out), "--tandem-root", str(self.root)]), \
                    patch.object(story_intake.Calls, "for_tandem") as model:
                story_intake.main()
                model.assert_not_called()
            intake = read(self.out / "intake-outcome.json")
            self.assertEqual(intake["status"], "infrastructure_error")
            self.assertIn("publisher or retrieval date", intake["reason"])
        trial(self.bundle, self.store, self.root / "valid", replay(final()), packet_evidence=True)
        text = (self.root / "valid/explanation.md").read_text()
        self.assertIn(f"`s2`: [{source['publisher']}]({source['url']}) (retrieved 2026-12-03) — {READING}", text)
        self.assertNotIn("retrieved sealed fixture", text)

    def test_verified_record_distinguishes_identical_quotations(self):
        source, receipt, document = self.web_record()
        legacy = bind(self.bundle, self.store)
        original = bind(self.bundle, self.store, packet_evidence=True)
        self.assertNotIn("web_sources", legacy.packet)
        for field, value, key in (("publisher", "City library", "publisher"),
                                  ("url", "https://archive.example/lab", "page"),
                                  ("retrieved_at", "2026-12-07", "retrieved")):
            with self.subTest(field=field):
                other = deepcopy(self.bundle)
                row = other["evidence"]["sources"][-1]
                row[field] = value
                other["brief"]["evidence_sha256"] = digest(other["evidence"])
                current = deepcopy(document)
                current["result"][key] = value
                save(receipt, current)
                self.assertEqual(bind(other, self.store).revision, legacy.revision)
                rev = bind(other, self.store, packet_evidence=True)
                self.assertNotEqual(rev.revision, original.revision)
                self.assertEqual(rev.content, original.content)
                self.assertEqual(rev.origins, original.origins)
                self.assertEqual(rev.packet["citation_map"], original.packet["citation_map"])
                for first in (False, True):
                    user = messages(rev, packet_evidence=True, lesson_first=first)[1]
                    payload = json.loads(user["content"])
                    self.assertEqual(payload["web_sources"], {
                        source["id"]: {k: row[k] for k in ("publisher", "url", "retrieved_at")}})
                    self.assertNotIn("citation_map", payload)
                    if first:
                        recovered = recover(user, legacy_rule=rev.packet["evidence_rule"])
                        self.assertEqual(recovered.revision, rev.revision)

    def test_acquisition_stays_bound_across_a_packet_edit(self):
        source, receipt, document = self.web_record()
        initial = bind(self.bundle, self.store, packet_evidence=True)
        seen = []

        def answer(label, inputs, schema, token):
            seen.append(json.loads(inputs[1]["content"])["web_sources"])
            item = {"location": LOC, "reason": "Identify the record.",
                    "replacement": "The School archive reports a reading of 50."}
            return dict(token=token, id=label, execution=True, final=final(item) if label == "review-01" else final())

        trial(self.bundle, self.store, self.out, answer, packet_evidence=True)
        self.assertEqual(seen, [initial.packet["web_sources"]] * 2)
        first = read(self.out / "review-01/decision.json")
        self.assertEqual(first["candidate"]["packet"]["web_sources"], seen[0])
        wrapped = read(self.out / "bundle.json")
        accepted, _ = read_packet_trial(wrapped, self.out)
        self.assertEqual(first["candidate"]["revision"], bind(accepted, self.store, packet_evidence=True).revision)
        document["result"]["publisher"] = "City archive"
        save(receipt, document)
        with self.assertRaisesRegex(ValueError, "publisher"):
            read_packet_trial(wrapped, self.out)

    def test_directory_omits_web_sources_with_no_retained_passage(self):
        source, _, _ = self.web_record()
        spare = {**source, "id": "unused"}
        self.bundle["evidence"]["sources"].append(spare)
        self.bundle["brief"]["evidence_sha256"] = digest(self.bundle["evidence"])
        rev = bind(self.bundle, self.store, packet_evidence=True)
        self.assertEqual(set(rev.packet["web_sources"]), {source["id"]})

    def test_one_retrieval_must_supply_all_document_metadata(self):
        source, receipt, document = self.web_record()
        first = bind(self.bundle, self.store)
        second = deepcopy(document)
        second["result"].update(publisher="Museum", retrieved="2026-12-06")
        save(self.store / "r2-01.json", second)
        self.assertEqual(bind(self.bundle, self.store).revision, first.revision)
        source["retrieved_at"] = second["result"]["retrieved"]
        self.bundle["brief"]["evidence_sha256"] = digest(self.bundle["evidence"])
        with self.assertRaisesRegex(ValueError, "publisher"):
            bind(self.bundle, self.store)
        source["publisher"] = second["result"]["publisher"]
        self.bundle["brief"]["evidence_sha256"] = digest(self.bundle["evidence"])
        bind(self.bundle, self.store)
        for key in ("publisher", "retrieved", "text"):
            damaged = deepcopy(second)
            if key == "text":
                damaged["result"][key] += " Changed."
            else:
                del damaged["result"][key]
            save(self.store / "r2-01.json", damaged)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "publisher"):
                bind(self.bundle, self.store)
        self.assertEqual(read(receipt), document)

    def test_authored_text_cannot_claim_a_web_publisher(self):
        bind(self.bundle, self.store)
        self.bundle["evidence"]["sources"][-1]["publisher"] = "School archive"
        self.bundle["brief"]["evidence_sha256"] = digest(self.bundle["evidence"])
        with self.assertRaisesRegex(ValueError, "publisher"):
            trial(self.bundle, self.store, self.out, self.fail, packet_evidence=True)
        self.assertFalse((self.out / "explanation.md").exists())

    def test_legacy_web_stages_withhold_before_losing_a_statement_citation(self):
        source = self.store.parent
        _, copy = evaluate(self.bundle, self.store, self.hash, final(attach(LOC)), execution=True)
        args = SimpleNamespace(web=True, prior_run=source)
        for damaged in (copy, {**copy, "schema_version": "BriefBundle/1"},
                        {**self.bundle, "schema_version": "BriefBundle/2"}):
            save(source / "bundle.json", damaged)
            for action in (lambda: prepare(args),
                           lambda: semantic.respond_to_intake(args, self.fail, damaged["request"]),
                           lambda: semantic.saved_draft(source, digest(damaged["request"])),
                           lambda: semantic.run(self.out, self.fail, {}, {}, [], previous=damaged)):
                with self.assertRaises(Stop) as stopped:
                    action()
                self.assertEqual(stopped.exception.status, "unsupported_brief_version")
            with patch.object(sys, "argv", ["story_intake", str(source / "bundle.json"), "--out", str(self.out),
                                           "--tandem-root", str(self.root)]), \
                    patch.object(story_intake.Calls, "for_tandem") as model:
                story_intake.main()
                model.assert_not_called()
            status = read(self.out / "intake-outcome.json")
            self.assertEqual(status["bundle_sha256"], digest(damaged))
            self.assertEqual(status["status"], "unsupported_brief_version")
        semantic.require_legacy_bundle(self.bundle)
        with patch.dict(os.environ, {"BRIEFGEN_REVIEW_PROFILE": "integrated"}):
            with self.assertRaisesRegex(ValueError, "unknown reviewer profile"):
                prepare(SimpleNamespace(web=True))

    def test_bundle_key_order_cannot_change_a_prompt(self):
        other = deepcopy(self.bundle)
        other["request"] = dict(reversed(list(other["request"].items())))
        fact = other["brief"]["content"]["facts"][0]
        other["brief"]["content"]["facts"][0] = dict(reversed(list(fact.items())))
        same = bind(read(self.root / "original/bundle.json"), self.store)
        reordered = bind(other, self.store)
        self.assertEqual(reordered.revision, same.revision)
        self.assertEqual(messages(reordered), messages(same))

    def test_caller_ids_remain_unambiguous_even_when_the_item_cannot_be_cited(self):
        for status in ("approved", "hypothetical", "lead", "uncertain"):
            for key in ("s1", "c1", "given"):
                with self.subTest(status=status, key=key):
                    b = deepcopy(self.bundle)
                    request, pack = b["request"], b["evidence"]
                    request["material"] = [{"id": key, "status": status, "text": "A second reading."},
                                           {"id": "given", "status": "approved", "text": READING}]
                    pack.update(material=request["material"], request_sha256=digest(request))
                    content = b["brief"]["content"]
                    content["derivations"] = [{"id": "c1", "expression": "1+1", "result": "2", "operands": ["s1"]}]
                    b["brief"] = semantic.make_brief(request, pack, content, 1)
                    for inspect in (lambda: semantic.require_legacy_bundle(b), lambda: bind(b, self.store),
                                    lambda: semantic.readable_brief(self.root, request, pack, content)):
                        with self.assertRaisesRegex(ValueError, "collide|duplicate artifact"):
                            inspect()
        self.assertFalse((self.root / "explanation.md").exists())

    def test_exhausted_shared_budget_blocks_copy(self):
        for i in range(3):
            self.assertTrue(claim(self.ledger, "story", "revision", i))
        result = trial(self.bundle, self.store, self.out, replay(final(attach(LOC))), ledger=self.ledger)
        self.assertEqual(result["status"], "resource_limit_reached")
        self.assertIsNone(result["accepted_sha256"])
        self.assertFalse((self.out / "review-01/candidate.json").exists())
        with self.assertRaises(FileExistsError):
            trial(self.bundle, self.store, self.out, replay(final()), ledger=self.ledger)

    def test_trial_rejects_a_changed_review_even_with_the_correct_return_token(self):
        for which in ("input", "schema", "reservation", "bundle"):
            out = self.root / which

            def change(label, inputs, schema, token):
                if which == "input":
                    inputs[1]["content"] = "{}"
                elif which == "schema":
                    schema.clear()
                else:
                    path = out / label / (which + ".json")
                    save(path, {**read(path), "revision": "stale"})
                return {"token": token, "execution": True, "id": "first", "final": final()}

            with self.assertRaisesRegex(ValueError, "inputs or reservation"):
                trial(self.bundle, self.store, out, change)
            self.assertTrue((out / "review-01/return.json").is_file())
            self.assertFalse((out / "review-01/decision.json").exists())

    def test_workflow_uses_the_same_ledger_through_an_inherited_stage(self):
        with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "1", ENVIRONMENT_KEY: str(self.ledger)}):
            settings = bind_budget(self.store.parent)
            self.assertEqual(claim(self.ledger, "earlier", "repair", 2), 1)
            save(self.store.parent / "terminal.json", {"status": "accepted", "bundle_sha256": self.hash,
                 "repair_budget": settings, "repair_history": ticket_history(settings)})
            with self.assertRaisesRegex(ValueError, "budget changed"):
                trial(self.bundle, self.store, self.root / "conflict", self.fail, ledger=self.root / "new.sqlite")
            del os.environ[ENVIRONMENT_KEY]
            with self.assertRaisesRegex(ValueError, "budget changed"):
                trial(self.bundle, self.store, self.root / "replaced", self.fail, ledger=self.root / "new.sqlite")
            result = trial(self.bundle, self.store, self.out, replay(final(attach(LOC))))
            self.assertEqual(result["status"], "resource_limit_reached")
            verify_budget(settings, result)
            self.assertEqual(len(result["repair_history"]), 1)
            self.assertFalse((self.out / "review-01/candidate.json").exists())

    def test_removing_spent_tickets_during_a_review_blocks_acceptance(self):
        def change(label, inputs, schema, token):
            if label == "review-02":
                self.ledger.unlink()
            return {"token": token, "execution": True, "id": label,
                    "final": final(attach(LOC)) if label == "review-01" else final()}
        with self.assertRaisesRegex(ValueError, "prior tickets"):
            trial(self.bundle, self.store, self.out, change, ledger=self.ledger)
        self.assertTrue((self.out / "review-02/return.json").exists())
        self.assertFalse((self.out / "outcome.json").exists())

    def test_an_offline_fixture_does_not_continue_a_historical_job(self):
        from analysis.integrated_transport import fixture_input

        archived = self.store.parent / "repair-ledger.sqlite3"
        claim(archived, "historical", "revise", 2)
        before = archived.read_bytes()
        with self.assertRaisesRegex(ValueError, "no durable repair budget"):
            trial(self.bundle, self.store, self.root / "unsafe", self.fail, ledger=self.ledger)
        revision = bind(self.bundle, self.store)
        bundle, snapshots = fixture_input(self.root, self.bundle, self.store, revision.revision)
        result = trial(bundle, snapshots, self.out, replay(final(attach(LOC)), final()))
        self.assertEqual(result["status"], "accept")
        self.assertFalse(result["release"])
        self.assertEqual(archived.read_bytes(), before)
        self.assertNotEqual(str(archived), result["repair_budget"]["ledger"])
        self.assertEqual(len(result["repair_history"]), 1)
        self.assertEqual((snapshots.parent / "bundle.json").read_bytes(), (self.store.parent / "bundle.json").read_bytes())

    def test_revisions_cannot_reset_the_three_repair_limit(self):
        drafts = [final(action(replacement=f"Reading {n}.")) for n in range(4)]
        result = trial(self.bundle, self.store, self.out, replay(*drafts), ledger=self.ledger)
        self.assertEqual([r.get("ticket") for r in result["history"]], [1, 2, 3, None])
        self.assertEqual(result["status"], "resource_limit_reached")
        self.assertIsNone(result["accepted_sha256"])

    def test_duplicate_return_and_cycle_fail_closed(self):
        def stale(label, inputs, schema, token):
            return {"token": token, "execution": True, "id": "same-response",
                    "final": final(attach(LOC)) if label == "review-01" else final()}
        r = trial(self.bundle, self.store, self.out, stale, ledger=self.ledger)
        self.assertEqual(r["status"], "incomplete")
        self.assertIsNone(r["accepted_sha256"])
        loop = replay(final(action(replacement="A new reading.")), final(action(replacement=READING)))
        r = trial(self.bundle, self.store, self.root / "cycle", loop, ledger=self.ledger)
        self.assertEqual(r["status"], "repeated_revision")
        self.assertIsNone(r["accepted_sha256"])

    def test_unverified_clearance_is_incomplete(self):
        def failed(label, inputs, schema, token):
            return {"token": token, "execution": False, "id": label, "final": final()}
        result = trial(self.bundle, self.store, self.out, failed, ledger=self.ledger)
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["accepted_sha256"])
        self.assertFalse((self.out / "review-01/explanation.md").exists())

    def test_packet_trial_preserves_the_sources_without_publishing_draft_citations(self):
        result = trial(self.bundle, self.store, self.out, replay(final()), packet_evidence=True)
        self.assertFalse(result["release"])
        self.assertEqual(result["repair_history"], [])
        self.assertEqual(result["accepted_sha256"], self.hash)
        saved = read(self.out / "bundle.json")
        self.assertEqual(saved["schema_version"], PACKET)
        self.assertEqual(read_packet_trial(saved, self.out), (self.bundle, result["repair_budget"]))
        self.assertFalse((self.out / "terminal.json").exists())
        text = (self.out / "explanation.md").read_text()
        self.assertNotIn("f2 → s1", text)
        self.assertNotIn("Evidence:", text)
        for row in self.bundle["evidence"]["passages"]:
            self.assertIn(f"`{row['id']}`", text)
            self.assertIn(row["quote"], text)
        with self.assertRaises(ValueError):
            bind(saved, self.store)
        for version in (PACKET, "BriefBundle/1"):
            with self.assertRaises(Stop) as stopped:
                semantic.require_legacy_bundle({**saved, "schema_version": version})
            self.assertEqual(stopped.exception.status, "unsupported_brief_version")

    def test_packet_trial_rechecks_the_repaired_revision_and_explicit_attribution(self):
        question = "Which record supplies the scale reading?"
        self.bundle = make_bundle(self.root / "attribution", ("scale", "citation", question,
                                  "The scale was checked.", READING, READING, "Record."), False)
        source = self.root / "attribution/retrieval"
        attribution = "The second record (s2) states that the final reading was 50."
        edit = {"location": LOC, "replacement": attribution, "reason": "The caller asks for the record."}
        result = trial(self.bundle, source, self.out, replay(final(edit), final()),
                       packet_evidence=True, lesson_first=True, ledger=self.ledger)
        self.assertEqual([e["decision"] for e in result["history"]], ["material_correction", "accept"])
        self.assertEqual([e.get("ticket") for e in result["history"]], [1, None])
        saved = read(self.out / "bundle.json")
        after, settings = read_packet_trial(saved, self.out)
        self.assertEqual(settings["ledger"], str(self.ledger.resolve()))
        self.assertEqual(after["brief"]["content"]["conclusion"]["explanation"], attribution)
        self.assertEqual(after["brief"]["content"]["facts"], self.bundle["brief"]["content"]["facts"])
        self.assertEqual(after["evidence"], self.bundle["evidence"])
        self.assertIn(attribution, (self.out / "explanation.md").read_text())
        with self.assertRaises(ValueError):
            read_packet_trial({**saved, "reviewed_bundle": self.bundle}, self.out)
        for part in ("return", "reservation", "decision", "bundle"):
            with self.subTest(changed=part):
                path = self.out / "review-02" / f"{part}.json"
                original = read(path)
                save(path, read(self.out / "review-01" / f"{part}.json"))
                with self.assertRaises(ValueError):
                    read_packet_trial(saved, self.out)
                save(path, original)
        for changed in ({"release": True}, {"status": "incomplete"}, {"lesson_first": False},
                        {"evidence_policy": "other"}, {"history": result["history"][:1]}):
            report = {**result, **changed}
            save(self.out / "outcome.json", report)
            with self.assertRaises(ValueError):
                read_packet_trial({**saved, "outcome_sha256": digest(report)}, self.out)
        save(self.out / "outcome.json", result)
        self.ledger.unlink()
        with self.assertRaisesRegex(ValueError, "prior tickets"):
            read_packet_trial(saved, self.out)

    def test_repair_with_an_existing_local_hint_needs_fresh_review_of_both_sentences(self):
        self.bundle["brief"]["content"]["conclusion"]["explanation"] = "The scale showed 25."
        _, draft = evaluate(self.bundle, self.store, digest(self.bundle), final(attach(LOC)), execution=True)
        first = bind(draft, self.store)
        correction = {"location": LOC, "reason": "The recorded reading is 50.",
                      "replacement": "The scale was checked. Its final reading was 50."}

        def invoke(label, inputs, schema, token):
            user = json.loads(inputs[1]["content"])
            self.assertEqual(user["retained_excerpts"], first.packet["retained_excerpts"])
            if label == "review-01":
                self.assertEqual(user["statement_citations"], {LOC: ["s2"]})
                return replay(final(correction))(label, inputs, schema, token)
            self.assertNotIn("statement_citations", user)
            self.assertIn("conclusion[1]", user["locations"])
            self.assertEqual(user["complete_brief"]["conclusion"]["explanation"], correction["replacement"])
            return replay(final())(label, inputs, schema, token)

        result = trial(draft, self.store, self.out, invoke, packet_evidence=True)
        self.assertEqual([r.get("ticket") for r in result["history"]], [1, None])
        self.assertEqual(read(self.out / "review-01/bundle.json"), draft)
        self.assertEqual(draft["schema_version"], "BriefBundle/2")
        after, _ = read_packet_trial(read(self.out / "bundle.json"), self.out)
        self.assertNotIn("claim_citations", after)
        self.assertEqual(after["schema_version"], "BriefBundle/1")
        self.assertEqual(after["evidence"], draft["evidence"])
        self.assertEqual(bind(after, self.store).origins, first.origins)
        self.assertIn(correction["replacement"], (self.out / "explanation.md").read_text())
        refused = trial(draft, self.store, self.root / "failed", replay(final(correction), "invalid"),
                        packet_evidence=True)
        self.assertEqual(refused["status"], "incomplete")
        self.assertFalse((self.root / "failed/bundle.json").exists())

    def test_packet_trial_binds_changes_to_their_own_ordered_tickets(self):
        self.bundle["brief"]["revision"] = 4
        self.assertEqual(claim(self.ledger, "previous", "rewrite", 4), 1)
        changes = [final({"location": LOC, "replacement": text, "reason": "Identify the record."}) for text in
                   ("The second record shows 50.", "The second record shows a reading of 50.")]
        result = trial(self.bundle, self.store, self.out, replay(*changes, final()),
                       packet_evidence=True, lesson_first=True, ledger=self.ledger)
        doc = read(self.out / "bundle.json")
        bundle, budget = read_packet_trial(doc, self.out)
        self.assertEqual(bundle["brief"]["revision"], 6)
        self.assertEqual([row.get("ticket") for row in result["history"]], [2, 3, None])
        self.assertIsNone(claim(self.ledger, "next", "story_revision", 2))
        for tickets in ([1, 2], [3, 2], [2, 2], [None, 3], [2, True], [2, 3, 3]):
            report = deepcopy(result)
            for row, ticket in zip(report["history"], tickets):
                if ticket is None:
                    del row["ticket"]
                else:
                    row["ticket"] = ticket
            save(self.out / "outcome.json", report)
            with self.subTest(tickets=tickets), self.assertRaisesRegex(ValueError, "ticket|history"):
                read_packet_trial(dict(doc, outcome_sha256=digest(report)), self.out)
        report = dict(result, repair_history=[])
        save(self.out / "outcome.json", report)
        with self.assertRaisesRegex(ValueError, "ticket"):
            read_packet_trial(dict(doc, outcome_sha256=digest(report)), self.out)
        self.assertEqual(ticket_history(budget), result["repair_history"])

    def test_packet_final_reservation_keeps_inherited_spending_even_without_edits(self):
        source = self.store.parent
        budget = bind_budget(source, ledger=self.ledger)
        self.assertEqual(claim(self.ledger, str(source.resolve()), "earlier", 2), 1)
        save(source / "terminal.json", {"repair_budget": budget, "repair_history": ticket_history(budget)})

        def accept(label, inputs, schema, token):
            self.assertEqual(claim(self.ledger, "concurrent", "story_revision", 2), 2)
            return replay(final())(label, inputs, schema, token)

        result = trial(self.bundle, self.store, self.out, accept, packet_evidence=True)
        doc = read(self.out / "bundle.json")
        self.assertEqual(result["repair_history"], ticket_history(budget)[:1])
        self.assertEqual(read_packet_trial(doc, self.out), (self.bundle, budget))
        report = dict(result, repair_history=[])
        save(self.out / "outcome.json", report)
        for remove in (False, True):
            if remove:
                self.ledger.unlink()
            with self.assertRaisesRegex(ValueError, "final review"):
                read_packet_trial(dict(doc, outcome_sha256=digest(report)), self.out)
        self.assertFalse(self.ledger.exists())

    def test_packet_key_distinguishes_assumptions_and_excludes_unverified_inputs(self):
        request, pack, draft = (self.bundle[k] for k in ("request", "evidence", "brief"))
        request["material"] = [{"id": status, "text": f"{status} measurement", "status": status}
                               for status in ("approved", "lead", "hypothetical", "uncertain")]
        pack.update(material=request["material"], request_sha256=digest(request))
        draft.update(request_sha256=digest(request), evidence_sha256=digest(pack))
        draft["content"]["derivations"] = [{"id": "example", "expression": "2*25",
                                           "operands": ["hypothetical"], "result": "50"}]
        draft["content"]["example"] = {"scenario": "Suppose we double the value.", "steps": ["step-1"],
                                       "origin": ["s1"], "result": READING, "assumptions": "Start at 25.",
                                       "limits": "For that assumption."}
        trial(self.bundle, self.store, self.out, replay(final()), packet_evidence=True)
        saved, _ = read_packet_trial(read(self.out / "bundle.json"), self.out)
        self.assertEqual(saved, self.bundle)
        text = (self.out / "explanation.md").read_text()
        self.assertIn("caller material (approved)", text)
        self.assertIn("caller material (hypothetical)", text)
        self.assertIn("`2*25 = 50` from hypothetical", text)
        self.assertNotIn("lead measurement", text)
        self.assertNotIn("uncertain measurement", text)
        self.assertNotIn("Origin:", text)

    def test_packet_rejection_cannot_supply_a_handoff(self):
        for status, response in [
            ("withhold", json.dumps({"basis": "Unclear.", "findings": [], "unresolved": ["Which value?"]})),
            ("incomplete", final(attach(LOC))),
        ]:
            out = self.root / status
            outcome = trial(self.bundle, self.store, out, replay(response), packet_evidence=True)
            self.assertEqual(outcome["status"], status)
            self.assertIsNone(outcome["accepted_sha256"])
            self.assertFalse((out / "bundle.json").exists())
            self.assertFalse((out / "explanation.md").exists())
            with self.assertRaises(ValueError):
                read_packet_trial({"schema_version": PACKET, "reviewed_bundle": self.bundle,
                                   "outcome_sha256": digest(outcome)}, out)


class Q8TransportTests(TestCase):
    """Test actual capture, request reconstruction and settlement with a stand-in server."""

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.folder = self.root / "session"
        self.folder.mkdir()
        self.original = self.root / "original"
        self.bundle = make_bundle(self.original, ("scale", "citation", "Which reading was recorded?",
                                  "The scale was checked.", READING, READING, "Record."), False)
        self.model = {"model": workflow.MODEL}
        self.call = SimpleNamespace(out=self.folder, endpoint="fixture", identity=self.model)
        self.requests = []
        self.fault = None
        self.enterContext(patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "1"}))
        os.environ.pop(ENVIRONMENT_KEY, None)
        self.session = self.enterContext(patch.object(workflow, "read_session", return_value=self.model))
        self.enterContext(patch.object(workflow, "WEIGHTS", digest(self.model)))
        self.enterContext(patch("scripts.research_q8_capture.api", side_effect=self.api))
        self.enterContext(patch("scripts.diagnose_reasoning.completion", side_effect=self.generate))
        self.enterContext(patch("builtins.print"))

    @staticmethod
    def encode(text, **kw):
        return SimpleNamespace(ids=[0, 128799, 31, 128803, 47, 128804, 128821])

    def api(self, _, route, data):
        if route == "/apply-template":
            return {"prompt": expected_text(data, False)}
        return {"tokens": self.encode(data["content"]).ids}

    def generate(self, _, data, timeout):
        self.assertEqual((timeout, data["seed"], data["max_tokens"], data["temperature"], data["cache_prompt"]),
                         (4200, 437, 13800, 1.0, False))
        n = len(self.requests)
        text = final(attach("facts/f2"), attach(LOC)) if n == 1 else final()
        identifier = "fixture-1" if self.fault == "duplicate" else f"fixture-{n}"
        return {"id": identifier, "choices": [{"message": {"content": text, "reasoning_content": "test trace"},
                 "finish_reason": "length" if self.fault == "length" and n == 2 else "stop"}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 100,
                          "completion_tokens_details": {"reasoning_tokens": 30}},
                "timings": {"prompt_ms": 100, "predicted_ms": 300, "prompt_n": 7, "predicted_n": 100}}

    def transact(self, binding, request, render):
        label = binding["label"]
        if self.fault == "stale":
            binding["token"] = "stale"
        first_write(self.folder / f"{label}.attempt.json", binding)
        self.requests.append(deepcopy(request))
        capture(self.call, label, request["messages"], schema=request["response_format"]["json_schema"]["schema"],
                seed=request["seed"], expected={"rendered_sha256": render["prompt_sha256"]})
        if self.fault == "wire":
            save(self.folder / f"{label}.request-wire.json", {**request, "seed": 1437})
        return self.folder

    def run_trial(self, fault=None):
        self.fault = fault
        invoke = workflow.q8_reviewer(self, self.transact, seed=437, prior_ids={"earlier"})
        return trial(self.bundle, self.original / "retrieval", self.root / (fault or "trial"), invoke)

    def test_each_revision_requires_its_own_audited_response(self):
        result = self.run_trial()
        self.assertEqual(result["status"], "accept")
        self.assertFalse(result["release"])
        self.assertEqual(result["qualification_credit"], 0)
        self.assertEqual(len(self.requests), 2)
        for n, (request, row) in enumerate(zip(self.requests, result["history"], strict=True), 1):
            packet = json.loads(request["messages"][1]["content"])
            self.assertEqual("s2" in packet["citation_map"][LOC]["direct"], n == 2)
            returned = read(self.root / f"trial/review-{n:02}/return.json")
            self.assertNotIn("test trace", json.dumps(returned))
            self.assertEqual(row["return_sha256"], digest(returned))
            self.assertEqual(returned["receipt"]["attempt"]["token"], row["token"])
            self.assertEqual(returned["receipt"]["audit"]["request_sha256"], digest(request))
        self.assertNotEqual(*[r["token"] for r in result["history"]])

    def test_stale_reservations_changed_requests_and_wrong_model_cannot_clear(self):
        for fault, message in (("stale", "requested brief"), ("wire", "wire body"), ("model", "Q8 reviewer")):
            with self.subTest(fault=fault):
                self.folder = self.call.out = self.root / f"session-{fault}"
                self.folder.mkdir()
                if fault == "model":
                    self.session.return_value = {"model": "other"}
                with self.assertRaisesRegex(ValueError, message):
                    self.run_trial(fault)
                self.assertFalse((self.root / fault / "review-01/candidate.json").exists())

    def test_repeated_completion_id_is_rejected_at_settlement(self):
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            self.run_trial("duplicate")
        self.assertEqual(len(self.requests), 2)

    def test_length_stop_with_a_parseable_clearance_is_incomplete(self):
        result = self.run_trial("length")
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["accepted_sha256"])
        self.assertFalse(read(self.root / "length/review-02/return.json")["execution"])
