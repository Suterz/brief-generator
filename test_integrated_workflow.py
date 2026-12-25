from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from briefgen import semantic, story_intake
from briefgen.contracts import digest, read, save
from briefgen.repair_budget import claim
from briefgen.review_bundle import bind, evaluate
from briefgen.reviewer_integrated import messages
from briefgen.workflow import prepare, Stop
from scripts.research_benchmark import make_bundle
from scripts.research_integrated_workflow import trial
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

    def test_exhausted_shared_budget_blocks_copy(self):
        for i in range(3):
            self.assertTrue(claim(self.ledger, "story", "revision", i))
        result = trial(self.bundle, self.store, self.out, replay(final(attach(LOC))), ledger=self.ledger)
        self.assertEqual(result["status"], "resource_limit_reached")
        self.assertIsNone(result["accepted_sha256"])
        self.assertFalse((self.out / "review-01/candidate.json").exists())
        with self.assertRaises(FileExistsError):
            trial(self.bundle, self.store, self.out, replay(final()), ledger=self.ledger)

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
